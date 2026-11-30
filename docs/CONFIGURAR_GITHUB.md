# Configurar GitHub para que solo tú aceptes cambios

Estos pasos se hacen **una vez**, en la web de GitHub, en tu repositorio `BrotherMoreno/Video-to-ascci`.

## 1. No agregues colaboradores
En **Settings → Collaborators** deja solo tu cuenta. Quien no sea colaborador **no puede escribir** en tu repositorio:
solo puede hacer un *fork* y proponer un Pull Request.

## 2. Protege la rama `main`
**Settings → Branches → Add branch ruleset** (o *Add classic branch protection rule*), objetivo `main`:

- Marca **Require a pull request before merging**.
- Marca **Require review from Code Owners** (usa el archivo `.github/CODEOWNERS`, que te pone a ti como dueño de todo).
- Marca **Block force pushes** y **Restrict deletions**.
- Si quieres que la regla también se aplique a ti, marca *Do not allow bypassing the above settings*. Si no, podrás seguir haciendo `push` directo (recomendado mientras trabajas solo).

Resultado: nadie puede cambiar `main` sin un Pull Request que tú apruebes.

## 3. Controla las ejecuciones automáticas
**Settings → Actions → General → Fork pull request workflows from outside collaborators**:
elige **Require approval for all outside collaborators**, para que el Pull Request de un extraño no ejecute código en tus Actions sin que lo autorices.

## 4. Mantén tu perfil y el repositorio listos
- **Settings → General → Features**: deja activados *Issues*; si no quieres discusiones, desactiva *Discussions* y *Wiki*.
- **Settings → Code security**: activa *Private vulnerability reporting*.
- Pon en la descripción del repositorio: "ASVI - video e imágenes a ASCII. Código público, uso no comercial. Colaboración solo con permiso del autor".

## 5. Cómo aceptar o rechazar un Pull Request
En la pestaña **Pull requests**: revisa los cambios (*Files changed*), comenta, y pulsa **Approve** y **Merge** si te gusta,
o **Close** si no. Nadie puede forzarte a aceptar nada.

## Qué NO se puede impedir
Cualquiera puede **hacer un fork** de un repositorio público (las condiciones de GitHub lo permiten) y **ver y descargar** el código.
La licencia CC BY-NC-ND es la que limita lo que pueden hacer después con él (no compartir versiones modificadas, no uso comercial).
Si algún día alguien la incumple, puedes pedirle a GitHub que retire el contenido (*DMCA*).
Si quieres un proyecto realmente cerrado, el repositorio tendría que ser **privado**.
