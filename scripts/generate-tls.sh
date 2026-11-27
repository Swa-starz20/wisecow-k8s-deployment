#!/usr/bin/env bash
set -euo pipefail

# ===========================================================================
# Option B: Direct Self-Signed TLS Secret Generator for Wisecow
# Generates a self-signed X.509 certificate for wisecow.local (with SAN)
# and creates/updates the `wisecow-tls` Secret in the `wisecow` namespace.
# ===========================================================================

NAMESPACE="${NAMESPACE:-wisecow}"
SECRET_NAME="${SECRET_NAME:-wisecow-tls}"
DOMAIN="${DOMAIN:-wisecow.local}"
DAYS="${DAYS:-365}"

TMP_DIR="$(mktemp -d)"
trap 'rm -rf "${TMP_DIR}"' EXIT

KEY_FILE="${TMP_DIR}/tls.key"
CERT_FILE="${TMP_DIR}/tls.crt"

echo "Generating self-signed TLS certificate for ${DOMAIN}..."
openssl req -x509 -nodes -days "${DAYS}" -newkey rsa:2048 \
  -keyout "${KEY_FILE}" \
  -out "${CERT_FILE}" \
  -subj "/CN=${DOMAIN}/O=Wisecow" \
  -addext "subjectAltName=DNS:${DOMAIN}"

echo "Ensuring namespace ${NAMESPACE} exists..."
kubectl create namespace "${NAMESPACE}" --dry-run=client -o yaml | kubectl apply -f -

echo "Creating/updating Kubernetes TLS secret ${SECRET_NAME} in namespace ${NAMESPACE}..."
kubectl create secret tls "${SECRET_NAME}" \
  --namespace "${NAMESPACE}" \
  --key "${KEY_FILE}" \
  --cert "${CERT_FILE}" \
  --dry-run=client -o yaml | kubectl apply -f -

echo "Done! TLS secret '${SECRET_NAME}' is ready in namespace '${NAMESPACE}'."
