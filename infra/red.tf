# Red que AWS crea por defecto en cada cuenta. Solo la leemos, no la administramos.
data "aws_vpc" "default" {
  default = true
}

resource "aws_security_group" "base" {
  name        = "ruta-sur-base"
  description = "Acceso a la base Postgres de Ruta Sur"
  vpc_id      = data.aws_vpc.default.id
}

# Única entrada permitida: Postgres, desde mi IP.
# No hay regla de salida: el grupo recuerda la conexión y deja volver la respuesta.
resource "aws_vpc_security_group_ingress_rule" "postgres_mi_ip" {
  security_group_id = aws_security_group.base.id
  description       = "Postgres desde mi IP"
  ip_protocol       = "tcp"
  from_port         = 5432
  to_port           = 5432
  cidr_ipv4         = var.mi_ip
}
