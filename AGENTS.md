<!-- SPECKIT START -->
For additional context about technologies to be used, project structure,
shell commands, and other important information, read the current Spec Kit
artifacts before implementing changes.

Primary context for this repository:

- `.specify/memory/constitution.md` defines non-negotiable project principles.
- `specs/000-project-baseline/` documents the current SmartBooking AI system.
- `specs/001-guided-menu-bot/` documents the next planned conversational phase.
- `specs/007-platform-admin-access-ui/plan.md` and `tasks.md` document the active commercial UI, invitation/recovery flows, and platform administration phase; check their current status before release.
- `specs/008-general-purpose-appointments/` contains a proposed plan to remove sector-specific assumptions from the appointment product; it is planning only and is not authorization to implement.
- `specs/010-reliable-appointments/plan.md` documents the proposed multi-business appointment design; complete its T001–T003 planning gates before implementation.

Main rule: specs are the source of truth. If older docs conflict with
`specs/000-project-baseline/`, follow the baseline and update stale docs when
the change requires it.
<!-- SPECKIT END -->

## Registro obligatorio de tareas (WORKLOG)

**Toda** tarea, fix o cambio de infraestructura debe quedar anotado en
`docs/WORKLOG.md`. Es el mecanismo para que otra sesión —humano o agente— sepa
qué se hizo, qué falta y por qué.

Antes de empezar:

1. Lee `docs/WORKLOG.md` y busca tu tarea en *Backlog*.
2. Si ya existe, actualiza su estado en lugar de duplicarla.
3. Al terminar, añade una entrada en *Registro de cambios* (más reciente arriba)
   indicando **qué**, **dónde**, **por qué** y **cómo se verificó**.
4. Si la tarea se difiere, déjala en el *Backlog* con el motivo y la fecha.
   Nunca se borra una entrada.

Esto aplica igual a cambios de código que a cambios en Railway, Vercel o Neon.

## Cambio de modelo para tareas asignadas

Antes de empezar una tarea marcada **Luna** o **Sol** en `tasks.md`, comprueba
el modelo activo. Si no coincide con el asignado, **detente y pide al usuario
que cambie al modelo indicado**. No ejecutes la tarea ni cambies de modelo o
delegues por tu cuenta mientras esperas. Una vez confirmado el cambio, retoma
la tarea desde su estado registrado en el WORKLOG. Si el modelo activo ya
coincide, continúa sin pedir otro cambio.

