import time

inicio = time.perf_counter()

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

print("Importación:", time.perf_counter() - inicio)

inicio = time.perf_counter()

fig, ax = plt.subplots()
ax.plot([1, 2, 3, 4], [10, 20, 15, 30])

fig.canvas.draw()

print("Renderizado:", time.perf_counter() - inicio)

plt.close(fig)
