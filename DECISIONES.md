# Decisiones del proyecto

Lo que figura como "lo que dije yo" sale de mis respuestas. Donde todavía no di un motivo, dice **pendiente**.

## Etapa 1. Base en AWS con Terraform

### 2026-12-23. Qué datos van a git

- **Opciones:** subir todo (135 MB); no subir ningún dato; subir solo lo que usa este proyecto.
- **Elegida:** solo los manuales, `preguntas_eval.jsonl` y `resumen.json`. Ventas, facturas y maestros quedan afuera.
- **Por qué (lo que dije yo):** que sea lo más conveniente y lo más profesional para una presentación.
- **Números:** de 135 MB a 273 KB.
- **En una empresa real:** los datos irían a un almacenamiento aparte, con versiones y permisos, no al repo.

### 2026-12-23. Cuenta de AWS separada

- **Opciones:** usar la cuenta de otro proyecto que ya tenía; crear una propia para Ruta Sur.
- **Elegida:** una propia (proyecto `RutaSur`, región `us-east-2`).
- **Por qué (lo que dije yo):** no quiero usar la misma sesión que el otro proyecto ni que se superpongan.
- **Números:** no aplica. Los créditos se comparten entre los proyectos.
- **En una empresa real:** también se separa por cuenta, y además desarrollo de producción.

### 2026-12-23. Terraform en vez de la consola de AWS

- **Opciones:** crear todo con clics; Terraform.
- **Elegida:** Terraform.
- **Por qué (lo que dije yo):** es un archivo y puedo cambiar la estructura en cualquier momento.
- **Corrección que me llevé:** el archivo no sirve para migrar a Azure tal cual, porque los recursos son de AWS. Se mantiene la herramienta, no el código.
- **Números:** 4 recursos creados en dos `apply`; la base tardó unos 5 minutos.
- **En una empresa real:** el state iría en un almacenamiento compartido con bloqueo, no en mi Mac.

### 2026-12-23. RDS chico, abierto solo a mi IP

- **Opciones:** Postgres en Docker local (gratis); RDS en AWS.
- **Elegida:** RDS `db.t4g.micro`, Postgres 17.9, 20 GB, `pgvector` 0.8.1. Entrada solo por el puerto 5432 desde mi IP. La contraseña está cifrada en Parameter Store y no queda en el state.
- **Por qué (lo que dije yo):** pendiente.
- **Números:** US$ 0,016 por hora la máquina; unos US$ 17,63 por mes con disco e IP pública si no se apaga. Presupuesto con aviso: US$ 15.
- **En una empresa real:** red privada, acceso por VPN y backups activados. Hoy no hay backups porque los datos se regeneran.

### 2026-12-23. Qué hacer con la base entre sesiones

- **Opciones:** dejarla prendida, apagarla o destruirla.
- **Elegida:** apagarla cuando no se usa.
- **Por qué (lo que dije yo):** la idea es ocuparla solamente cuando esté en demostración.
- **Números:** prendida, unos US$ 17,63 por mes; apagada, el disco sigue costando US$ 2,30 por mes. AWS la vuelve a prender sola a los 7 días.
- **En una empresa real:** producción queda siempre prendida; las bases de desarrollo se apagan solas fuera de horario.

### Lo que salió mal

- El login de AWS quedó trabado preguntando la región. Se resolvió configurándola antes con `aws configure set region`.
- La primera región propuesta fue `us-east-1`, pero a esta cuenta le corresponde `us-east-2`.
