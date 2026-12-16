# Reels automáticos – Interesseiros de Plantão

Todo dia 20 o GitHub monta 20 Reels verticais (1080×1920, ~10 s) a partir do catálogo do DivulgaLinks:
vídeo de pet do Pixabay + gancho → foto do produto com zoom + loja → "Comenta QUERO".
Os vídeos saem sem música (a música da biblioteca entra no Metricool) e ficam em **Releases**.
O Apps Script `importarReels` copia os vídeos e as legendas para o Drive e para a planilha.

Segredos (Settings → Secrets and variables → Actions): `PIXABAY_KEY` (ou `PEXELS_KEY`) e `CATALOGO_CSV`.
Remédios ficam de fora. Produtos já usados ficam em `usados.json`.
