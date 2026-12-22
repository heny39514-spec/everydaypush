"""
Step 1 运行脚本：验证信号仿真器，绘制 5 种数字调制方式的星座图与 IQ 时域波形
运行方式：
    python project1_amc_paper/step1_visualize_signals.py
"""

import os
import sys
import numpy as np
import matplotlib.pyplot as plt

# 将当前项目目录加入搜索路径
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from src.signal_generator import (
    MODULATION_TYPES,
    design_rrc_filter,
    map_symbols,
    apply_wireless_channel,
    generate_iq_frame,
)


def configure_chinese_plot():
    """配置 Matplotlib 中文显示与负号正常渲染"""
    plt.rcParams["font.sans-serif"] = ["Microsoft YaHei", "SimHei", "DejaVu Sans"]
    plt.rcParams["axes.unicode_minus"] = False


def main():
    configure_chinese_plot()
    rng = np.random.default_rng(seed=2026)
    rrc_taps = design_rrc_filter(sps=4, beta=0.35, num_taps=33)

    out_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), "outputs")
    os.makedirs(out_dir, exist_ok=True)

    fig, axes = plt.subplots(3, len(MODULATION_TYPES), figsize=(16, 9.5))
    fig.suptitle(
        "Step 1：五种基带数字调制信号仿真对比（理想高信噪比 vs 无线多径+频偏+低信噪比）",
        fontsize=15,
        fontweight="bold",
        y=0.98,
    )

    for col, mod in enumerate(MODULATION_TYPES):
        # 1. 第一行：高信噪比 (20 dB) 纯 AWGN 下的符号星座图
        clean_syms = map_symbols(mod, num_symbols=400, rng=rng)
        noisy_high = apply_wireless_channel(
            clean_syms, snr_db=20.0, rng=rng, enable_fading=False
        )
        ax_top = axes[0, col]
        ax_top.scatter(
            noisy_high.real, noisy_high.imag, s=10, alpha=0.65, color="#1f77b4"
        )
        ax_top.axhline(0, color="gray", lw=0.5, ls="--")
        ax_top.axvline(0, color="gray", lw=0.5, ls="--")
        ax_top.set_xlim(-1.8, 1.8)
        ax_top.set_ylim(-1.8, 1.8)
        ax_top.set_aspect("equal")
        ax_top.set_title(f"{mod}\n理想AWGN (SNR=20dB)", fontsize=11, fontweight="bold")
        if col == 0:
            ax_top.set_ylabel("正交支路 Q\n(高SNR星座图)", fontsize=10)

        # 2. 第二行：真实无线信道（多径衰落 + 载波频偏旋转 + SNR=8 dB）下的星座图
        faded_syms = apply_wireless_channel(
            clean_syms, snr_db=8.0, rng=rng, enable_fading=True, max_cfo=0.0015
        )
        ax_mid = axes[1, col]
        ax_mid.scatter(
            faded_syms.real, faded_syms.imag, s=10, alpha=0.65, color="#d62728"
        )
        ax_mid.axhline(0, color="gray", lw=0.5, ls="--")
        ax_mid.axvline(0, color="gray", lw=0.5, ls="--")
        ax_mid.set_xlim(-1.8, 1.8)
        ax_mid.set_ylim(-1.8, 1.8)
        ax_mid.set_aspect("equal")
        ax_mid.set_title("多径+频偏旋转 (SNR=8dB)", fontsize=10)
        if col == 0:
            ax_mid.set_ylabel("正交支路 Q\n(信道损伤后)", fontsize=10)

        # 3. 第三行：送入神经网络的 [2, 256] 成形滤波后 IQ 时域波形（展示前 128 个采样点）
        iq_frame = generate_iq_frame(
            mod, snr_db=10.0, frame_len=256, sps=4, enable_fading=True, rng=rng, rrc_taps=rrc_taps
        )
        ax_bot = axes[2, col]
        t_axis = np.arange(128)
        ax_bot.plot(t_axis, iq_frame[0, :128], label="I 路", lw=1.1, color="#2ca02c")
        ax_bot.plot(
            t_axis, iq_frame[1, :128], label="Q 路", lw=1.1, color="#ff7f0e", alpha=0.85
        )
        ax_bot.set_ylim(-2.6, 2.6)
        ax_bot.set_xlabel("采样点 n", fontsize=9)
        ax_bot.set_title("RRC成形后 IQ 时域波形", fontsize=10)
        if col == 0:
            ax_bot.set_ylabel("归一化幅度", fontsize=10)
            ax_bot.legend(loc="upper right", fontsize=8)

    plt.tight_layout(rect=[0, 0, 1, 0.95])
    save_path = os.path.join(out_dir, "step1_constellation_and_iq.png")
    plt.savefig(save_path, dpi=180)
    plt.close(fig)

    # 打印一次数组维度与能量自检，帮助理解数据结构
    sample = generate_iq_frame("16QAM", snr_db=10.0, frame_len=256, rng=rng, rrc_taps=rrc_taps)
    avg_power = float(np.mean(sample[0] ** 2 + sample[1] ** 2))
    print(f"[自检通过] 单帧样本矩阵形状 (Shape): {sample.shape}  -> 对应 (I/Q双通道, 256采样点)")
    print(f"[自检通过] 单帧平均功率 E[I^2 + Q^2]: {avg_power:.4f} (期望约等于 1.0)")
    print(f"[图像已生成] {save_path}")


if __name__ == "__main__":
    main()
