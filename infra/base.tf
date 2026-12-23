# La contraseña es "efímera": Terraform la usa pero no la guarda en el state.
ephemeral "random_password" "base" {
  length  = 32
  special = false # sin símbolos, para poder usarla en una URL de conexión
}

# Para cambiar la contraseña, sumar 1 a este número y aplicar.
locals {
  version_clave = 1
}

# Copia cifrada en AWS, para poder leerla cuando nos conectamos.
resource "aws_ssm_parameter" "clave_base" {
  name             = "/ruta-sur/base/clave"
  description      = "Clave de la base Postgres de Ruta Sur"
  type             = "SecureString"
  value_wo         = ephemeral.random_password.base.result
  value_wo_version = local.version_clave
}

resource "aws_db_instance" "base" {
  identifier     = "ruta-sur"
  engine         = "postgres"
  engine_version = "17"
  instance_class = "db.t4g.micro"

  allocated_storage = 20
  storage_type      = "gp3"
  storage_encrypted = true

  db_name             = "rutasur"
  username            = "rutasur"
  password_wo         = ephemeral.random_password.base.result
  password_wo_version = local.version_clave

  # Tiene dirección pública, pero el grupo de seguridad solo deja entrar a mi IP.
  publicly_accessible    = true
  vpc_security_group_ids = [aws_security_group.base.id]

  # Los datos se regeneran con el generador: sin backups ni copia final al destruir.
  # En una empresa real, esto iría al revés.
  backup_retention_period = 0
  skip_final_snapshot     = true
}
