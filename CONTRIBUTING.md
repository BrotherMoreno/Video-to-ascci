# Cómo colaborar con ASVI

ASVI es un proyecto desarrollado y mantenido por **Brother Pablo Moreno** ([@BrotherMoreno](https://github.com/BrotherMoreno)).
El código es público para que lo puedas ver y aprender de él, pero **no es de uso libre**: está bajo la licencia
[CC BY-NC-ND 4.0](LICENSE) (uso no comercial, con crédito y sin obras derivadas).

## Quién decide qué entra

**Solo el autor acepta cambios.** Nadie más tiene permiso para escribir directamente en el repositorio ni para aprobar
sus propios cambios. Cualquier persona puede *proponer* una mejora, y el autor decide si la acepta, la pide modificar o la rechaza,
sin obligación de dar explicaciones.

## Cómo proponer una mejora

1. Abre primero un **Issue** describiendo el error o la idea (así se evita trabajo en vano).
2. Si el autor te dice que le interesa, haz un **fork** del repositorio, crea una rama y manda un **Pull Request**.
3. Un Pull Request tiene que ser pequeño y estar enfocado en una sola cosa.
4. Espera la revisión. Puede pedirte cambios, y puede que finalmente no se acepte.

Reportar errores de seguridad: no abras un Issue público; escribe al autor por GitHub ([@BrotherMoreno](https://github.com/BrotherMoreno)).

## Condiciones de una contribución

Al enviar un Pull Request (o cualquier código, texto o imagen) declaras y aceptas que:

- Lo escribiste tú, o tienes permiso para aportarlo, y no copia código con otra licencia ni material con derechos de terceros.
- **Conservas la autoría** de tu contribución, y se te dará crédito en el historial de Git cuando se acepte.
- Le concedes a Brother Pablo Moreno una licencia **perpetua, mundial, gratuita e irrevocable** para usar, modificar,
  reproducir y distribuir tu contribución como parte de ASVI, bajo la licencia del proyecto o bajo otra que el autor elija en el futuro
  (por ejemplo, para publicar versiones comerciales o cambiar de licencia).
- No tienes derecho a publicar por tu cuenta versiones modificadas de ASVI (la licencia no lo permite). Tu fork existe solo para proponer cambios.
- Aceptar una contribución no te da la propiedad del proyecto ni ningún derecho sobre el nombre "ASVI" o su icono.

## Estilo del código

- Python 3.10+, comentarios y textos de la interfaz en español.
- Antes de enviar: ejecuta `python run.py --selftest` y `npm run check`.
- No agregues dependencias nuevas sin hablarlo antes.

*Este documento es una guía práctica, no asesoría legal.*
