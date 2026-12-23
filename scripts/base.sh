#!/usr/bin/env bash
# Atajos para la base en AWS: conectar, estado, apagar, prender.
set -euo pipefail

export AWS_PROFILE=ruta-sur AWS_REGION=us-east-2
ID=ruta-sur

estado() {
  aws rds describe-db-instances --db-instance-identifier "$ID" \
    --query 'DBInstances[0].DBInstanceStatus' --output text
}

case "${1:-}" in
  conectar)
    shift
    PGHOST=$(aws rds describe-db-instances --db-instance-identifier "$ID" \
      --query 'DBInstances[0].Endpoint.Address' --output text)
    # La clave se lee al momento y no se imprime ni se guarda en disco.
    PGPASSWORD=$(aws ssm get-parameter --name /ruta-sur/base/clave \
      --with-decryption --query Parameter.Value --output text)
    export PGHOST PGPASSWORD PGUSER=rutasur PGDATABASE=rutasur PGSSLMODE=require PGCONNECT_TIMEOUT=10
    exec psql "$@"
    ;;
  estado) estado ;;
  apagar)
    aws rds stop-db-instance --db-instance-identifier "$ID" --query 'DBInstance.DBInstanceStatus' --output text
    echo "Ojo: AWS la vuelve a prender sola a los 7 días."
    ;;
  prender)
    aws rds start-db-instance --db-instance-identifier "$ID" --query 'DBInstance.DBInstanceStatus' --output text
    ;;
  *) echo "Uso: $0 conectar|estado|apagar|prender" >&2; exit 1 ;;
esac
