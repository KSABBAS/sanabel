# %% [markdown]
# # 🌾 Sanabel: المشغّل (worker)
#
# خلية واحدة. شغّلها وسيبها. هتشغّل كل الشغل اللي Claude بيحطه في الطابور، **وتفضل مستنية شغل جديد** من غير ما تعمل حاجة.
# - السجلات كلها في `Sanabel/runs/` على الدرايف.
# - لو وقفت أو الـ session فصلت، شغّلها تاني وهتكمّل من آخر checkpoint.
# - لو مفيش شغل جديد لمدة 8 ساعات، بتقف لوحدها (dead-man).

# %%
from google.colab import drive
drive.mount('/content/drive')
import sys
sys.path.insert(0, '/content/drive/MyDrive/Sanabel/code')
for m in [m for m in list(sys.modules) if m.split('.')[0] == 'sanabel']:
    del sys.modules[m]
from sanabel import launcher
launcher.serve()
