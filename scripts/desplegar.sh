#!/usr/bin/env bash
# Sube a producción (mivuelta.aiautomatorsmx.com) una rama ya probada.
# Uso, en ghost:  ~/dia-resuelto-prod/scripts/desplegar.sh [rama]   (por omisión: luis/interfaz)
#
# 1. Junta la rama con main en ~/dia-resuelto-prod.
# 2. Corre ruff + pytest. Si algo falla, regresa a como estaba y no toca el servicio.
# 3. Actualiza main, reinicia el servicio y corre las pruebas de funcionamiento contra la URL.
#    Si fallan, regresa a la versión anterior y reinicia otra vez.
set -euo pipefail
# Todo va entre llaves: bash lo lee completo antes de que el checkout cambie este archivo.
{

RAMA="${1:-luis/interfaz}"
PROD="$HOME/dia-resuelto-prod"
cd "$PROD"

if [ -n "$(git status --porcelain --untracked-files=no)" ]; then
  echo "✋ Hay cambios sin commit en $PROD; no despliego. Revisa con: git -C $PROD status" >&2
  exit 1
fi

ANTERIOR="$(git rev-parse HEAD)"
MAIN="$(git rev-parse main)"

regresar() {
  echo "↩️  Regresando a ${ANTERIOR:0:7}…" >&2
  git merge --abort 2>/dev/null || true
  git checkout -q --detach "$ANTERIOR"
  uv sync -q --frozen
}

IDENTIDAD=()
[ -n "$(git config user.name || true)" ] || IDENTIDAD=(-c user.name=desplegar -c user.email=noreply@example.com)

git checkout -q --detach main
if ! git "${IDENTIDAD[@]}" merge -q --no-edit "$RAMA"; then
  echo "❌ La rama $RAMA choca con main (conflicto). Avísale a Miguel." >&2
  regresar
  exit 1
fi

uv sync -q --frozen
if ! make -s check; then
  echo "❌ Fallaron las pruebas; producción no se tocó." >&2
  regresar
  exit 1
fi

systemctl --user restart dia-resuelto
sleep 4
if ! uv run python -m scripts.probar_prod --solo funcionamiento; then
  echo "❌ La página no responde bien con el cambio." >&2
  regresar
  systemctl --user restart dia-resuelto
  exit 1
fi

git update-ref refs/heads/main HEAD "$MAIN"
echo "✅ Desplegado $(git log --oneline -1). main ya incluye $RAMA."
exit 0
}
