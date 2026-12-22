# 零基础第 1 小步：只用十几行代码，亲手造出 QPSK 信号并加一点噪声
import numpy as np                  # 导入数学工具包 numpy，起个简称叫 np
import matplotlib.pyplot as plt     # 导入画图工具包，起个简称叫 plt

# 第1句：随机扔硬币，生成 200 个 0 或 1（代表我们要发送的横坐标比特）
bit_I = np.random.randint(0, 2, size=200)   # 注意：Python 的 (0, 2) 意思是只取 0 和 1，不包含 2！

# 第2句：把 {0, 1} 变成 {-1, +1}（因为 0*2-1 = -1，1*2-1 = +1）
I = bit_I * 2 - 1

# 第3句：同样的方法，生成纵坐标 Q 的 {-1, +1}
bit_Q = np.random.randint(0, 2, size=200)
Q = bit_Q * 2 - 1

# 第4句：把横坐标 I 和纵坐标 Q 拼成复数信号 s = (I + j*Q) / 根号2
# 为什么要除以根号2？因为点 (1, 1) 到原点的距离是 根号(1^2 + 1^2) = 根号2，除以它之后正好落在半径为 1 的圆上！
s = (I + 1j * Q) / np.sqrt(2)

# 第5句：加一点空气里的随机杂音（高斯白噪声）
noise = 0.15 * (np.random.randn(200) + 1j * np.random.randn(200))
received = s + noise

# 第6句：把收到的 200 个点画在图上（实部当 x 轴，虚部当 y 轴）
plt.figure(figsize=(5, 5))
plt.scatter(received.real, received.imag)
plt.axhline(0, color="gray", linestyle="--")
plt.axvline(0, color="gray", linestyle="--")
plt.title("My First QPSK Signal (200 points)")
plt.savefig("e:/everyday/project1_amc_paper/outputs/baby_step1_qpsk.png", dpi=150)
print("成功！前 5 个发送符号是：", s[:5])
