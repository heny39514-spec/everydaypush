"""
Step 1 核心模块：无线通信 IQ 复基带信号与信道损伤仿真器
=========================================================
【给熟悉 MATLAB/C 同学的 Python/NumPy 速查对照】
1. 虚数单位：MATLAB 写 `1i` 或 `1j`，Python 必须写 `1j`（前面要有数字，不能单写 `j`）。
2. 数组索引：MATLAB 从 1 开始且包含终点 `x(1:4)`；Python 从 0 开始且左闭右开 `x[0:4]`。
3. 采样抽取：MATLAB 写 `x(1:sps:end)`；Python 写 `x[::sps]`。
4. 矩阵/向量运算：NumPy 的 `*` 默认就是逐元素相乘（相当于 MATLAB 的 `.*`）！
"""

from __future__ import annotations
import numpy as np


MODULATION_TYPES = ["BPSK", "QPSK", "8PSK", "16QAM", "64QAM"]


def design_rrc_filter(sps: int = 4, beta: float = 0.35, num_taps: int = 33) -> np.ndarray:
    """
    设计根升余弦（Root Raised Cosine, RRC）成形滤波器冲激响应 h(t)。
    对应《通信原理》：消除码间串扰（ISI），收发两端各放一个 RRC，级联后等于升余弦滤波器。

    参数:
        sps: 每个符号的采样点数 (Samples Per Symbol)，相当于过采样倍数
        beta: 滚降系数 (Roll-off factor, 0 ~ 1)，越大带宽越宽、时域拖尾衰减越快
        num_taps: 滤波器抽头数（奇数，保证严格对称线性相位）
    """
    # 生成以符号周期 T_s 归一化的时间轴 t/T_s，例如 [-4, ..., 0, ..., +4]
    # 相当于 MATLAB: t = (-(num_taps-1)/2 : (num_taps-1)/2) / sps;
    n = np.arange(num_taps) - (num_taps - 1) / 2.0
    t = n / float(sps)

    h = np.zeros_like(t, dtype=np.float64)
    for i, ti in enumerate(t):
        # 处理分母为 0 的两个特殊奇异点：t = 0 和 |t| = 1 / (4 * beta)
        if np.isclose(ti, 0.0):
            h[i] = 1.0 - beta + (4.0 * beta / np.pi)
        elif beta > 0 and np.isclose(abs(ti), 1.0 / (4.0 * beta)):
            h[i] = (beta / np.sqrt(2.0)) * (
                (1.0 + 2.0 / np.pi) * np.sin(np.pi / (4.0 * beta))
                + (1.0 - 2.0 / np.pi) * np.cos(np.pi / (4.0 * beta))
            )
        else:
            numerator = np.sin(np.pi * ti * (1.0 - beta)) + 4.0 * beta * ti * np.cos(
                np.pi * ti * (1.0 + beta)
            )
            denominator = np.pi * ti * (1.0 - (4.0 * beta * ti) ** 2)
            h[i] = numerator / denominator

    # 滤波器能量归一化，保证滤波前后信号功率不变
    h = h / np.sqrt(np.sum(h ** 2))
    return h


def map_symbols(mod_type: str, num_symbols: int, rng: np.random.Generator) -> np.ndarray:
    """
    生成随机数字调制符号 s = I + j*Q，并进行【单位平均功率归一化】 E[|s|^2] = 1。
    【复试高频考点】：为什么不同调制方式必须做平均功率归一化？
    答：如果不归一化，16QAM 坐标为 {±1, ±3}，平均功率为 10，而 QPSK 平均功率为 1；
    直接加同样方差的噪声会导致 16QAM 信噪比虚高 10 倍（10 dB），实验对比完全失真！
    """
    if mod_type == "BPSK":
        # 2 个相位点：{-1, +1} + 0j，平均功率本身就是 1
        idx = rng.integers(0, 2, size=num_symbols)
        symbols = (2.0 * idx - 1.0) + 0.0j

    elif mod_type == "QPSK":
        # 4 个相位点：{±1 ± 1j} / sqrt(2)，除以 sqrt(2) 后 |s|^2 = (1+1)/2 = 1
        i_val = 2.0 * rng.integers(0, 2, size=num_symbols) - 1.0
        q_val = 2.0 * rng.integers(0, 2, size=num_symbols) - 1.0
        symbols = (i_val + 1j * q_val) / np.sqrt(2.0)

    elif mod_type == "8PSK":
        # 单位圆上均匀分布的 8 个相位点 exp(j * 2*pi*m / 8)
        m = rng.integers(0, 8, size=num_symbols)
        symbols = np.exp(1j * (2.0 * np.pi * m / 8.0 + np.pi / 8.0))

    elif mod_type == "16QAM":
        # I、Q 两路各自独立取 {-3, -1, +1, +3}
        # 平均功率 E[I^2 + Q^2] = 2 * ((1^2 + 3^2) / 2) = 10，因此除以 sqrt(10)！
        levels = np.array([-3.0, -1.0, 1.0, 3.0])
        i_val = rng.choice(levels, size=num_symbols)
        q_val = rng.choice(levels, size=num_symbols)
        symbols = (i_val + 1j * q_val) / np.sqrt(10.0)

    elif mod_type == "64QAM":
        # I、Q 两路各自独立取 {-7, -5, -3, -1, +1, +3, +5, +7}
        # 平均功率 E[I^2 + Q^2] = 2 * ((1+9+25+49)/4) = 42，因此除以 sqrt(42)！
        levels = np.array([-7.0, -5.0, -3.0, -1.0, 1.0, 3.0, 5.0, 7.0])
        i_val = rng.choice(levels, size=num_symbols)
        q_val = rng.choice(levels, size=num_symbols)
        symbols = (i_val + 1j * q_val) / np.sqrt(42.0)

    else:
        raise ValueError(f"不支持的调制类型: {mod_type}")

    return symbols.astype(np.complex64)


def apply_wireless_channel(
    tx_signal: np.ndarray,
    snr_db: float,
    rng: np.random.Generator,
    enable_fading: bool = True,
    max_cfo: float = 0.002,
) -> np.ndarray:
    """
    模拟真实无线接收链路损伤：
    1. 多径/瑞利衰落（Multipath Fading）
    2. 晶振不匹配引起的载波频偏（CFO）与随机初相（Phase Offset）
    3. 加性高斯白噪声（AWGN）
    """
    rx = tx_signal.copy().astype(np.complex64)
    n_samples = len(rx)

    if enable_fading:
        # 1. 轻量级三径莱斯/瑞利混合信道（主径 + 两条弱反射多径）
        # 模拟室内/城区无线电磁传播中的微弱多径失真
        delays = [0, 2, 5]
        gains = np.array([1.0, 0.22, 0.10], dtype=np.float32)
        taps = np.zeros(max(delays) + 1, dtype=np.complex64)
        # 主径带确定性视距分量 (LoS) + 随机散射，次径为复高斯随机散射
        taps[0] = gains[0] * np.exp(1j * rng.uniform(0, 2 * np.pi))
        for d, g in zip(delays[1:], gains[1:]):
            rayleigh = (rng.standard_normal() + 1j * rng.standard_normal()) / np.sqrt(2.0)
            taps[d] = g * rayleigh
        taps = taps / np.sqrt(np.sum(np.abs(taps) ** 2))
        rx = np.convolve(rx, taps, mode="same")

        # 2. 载波频偏 (CFO) 与随机相位旋转: r(n) = x(n) * exp(j * (2*pi*f_off*n + phi_0))
        cfo = rng.uniform(-max_cfo, max_cfo)
        phi0 = rng.uniform(0.0, 2.0 * np.pi)
        n_idx = np.arange(n_samples, dtype=np.float32)
        rx = rx * np.exp(1j * (2.0 * np.pi * cfo * n_idx + phi0))

    # 3. 精确按 SNR (dB) 添加复高斯白噪声 AWGN
    # SNR_linear = 10^(SNR_dB / 10) = P_signal / P_noise
    sig_power = float(np.mean(np.abs(rx) ** 2)) + 1e-12
    snr_linear = 10.0 ** (snr_db / 10.0)
    noise_power = sig_power / snr_linear
    # 注意：复高斯噪声 n = n_I + j*n_Q，总功率为 P_noise，则实部和虚部方差各占一半 P_noise / 2！
    noise_std = np.sqrt(noise_power / 2.0)
    noise = noise_std * (
        rng.standard_normal(n_samples) + 1j * rng.standard_normal(n_samples)
    )
    rx = rx + noise.astype(np.complex64)

    # 接收机自动增益控制（AGC）：将接收帧总能量重新归一化为单位功率，送入后续特征提取/神经网络
    rx = rx / (np.sqrt(np.mean(np.abs(rx) ** 2)) + 1e-8)
    return rx.astype(np.complex64)


def generate_iq_frame(
    mod_type: str,
    snr_db: float,
    frame_len: int = 256,
    sps: int = 4,
    enable_fading: bool = True,
    rng: np.random.Generator | None = None,
    rrc_taps: np.ndarray | None = None,
) -> np.ndarray:
    """
    生成一帧形状为 (2, frame_len) 的基带 IQ 信号样本：
    第 0 行是同相分量 I(n) = Re{r(n)}，第 1 行是正交分量 Q(n) = Im{r(n)}。
    这正是 RadioML 数据集以及 IEEE TWC 2025 论文标准输入格式！
    """
    if rng is None:
        rng = np.random.default_rng()
    if rrc_taps is None:
        rrc_taps = design_rrc_filter(sps=sps)

    # 多生成几个保护符号，去掉滤波器首尾暂态边缘
    guard_symbols = 8
    num_symbols = frame_len // sps + 2 * guard_symbols
    symbols = map_symbols(mod_type, num_symbols=num_symbols, rng=rng)

    # 上采样（插零）：每两个符号之间插入 sps-1 个 0，相当于 MATLAB 的 upsample(symbols, sps)
    upsampled = np.zeros(num_symbols * sps, dtype=np.complex64)
    upsampled[::sps] = symbols

    # 通过根升余弦成形滤波器，并放大 sqrt(sps) 保持采样平均功率为 1
    tx_shaped = np.convolve(upsampled, rrc_taps, mode="same") * np.sqrt(sps)

    # 截取中间稳定段，长度为 frame_len（例如 256 个采样点）
    start = guard_symbols * sps
    tx_frame = tx_shaped[start : start + frame_len]

    # 过无线信道并转换为 [2, L] 实数张量格式（因为普通神经网络卷积层默认处理实数双通道）
    rx_complex = apply_wireless_channel(
        tx_frame, snr_db=snr_db, rng=rng, enable_fading=enable_fading
    )
    iq_tensor = np.stack([rx_complex.real, rx_complex.imag], axis=0).astype(np.float32)
    return iq_tensor
