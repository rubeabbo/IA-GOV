# IA-Gov

**IA-Gov es una arquitectura de gobernanza para coordinar el trabajo entre personas, agentes de IA y herramientas.** Parte de una pregunta práctica: cuando intervienen varios especialistas, ¿quién se hace cargo de que el resultado siga respondiendo al pedido original?

La persona que dirige la misión fija el objetivo y los límites. **Arquitecto** traduce ese mandato en requisitos verificables y asigna cada uno a un responsable. Los especialistas producen e integran las piezas. **Cerbero** vuelve al pedido original, inspecciona el entregable y documenta qué pudo comprobar. La decisión final queda en manos humanas.

Este repositorio reúne las definiciones de los agentes, sus contratos de trabajo, el catálogo y los casos de prueba. Para ejecutarlos hace falta un entorno que cargue los perfiles y les dé acceso a las herramientas previstas. Las conexiones, los permisos y la persistencia dependen de ese entorno.

## Una misión de ejemplo

Supongamos que pedís un tablero para decidir dónde ampliar la atención. El pedido incluye una condición: al seleccionar un centro, tenés que poder ver sus datos y el período al que corresponden.

| Momento | Quién interviene | Qué tiene que quedar |
| --- | --- | --- |
| Acordar el resultado | Dirección humana y Arquitecto | Un criterio de aceptación concreto: elegir un centro conocido y contrastar sus valores con la fuente del mismo período. |
| Construir el tablero | Data Management y los especialistas asignados | Indicadores con fuente y período identificables, integrados en una vista que permita seleccionar el centro. |
| Verificar la entrega | Cerbero | El centro elegido, el valor esperado, el observado en la vista final y el dictamen. Si falta acceso, la comprobación queda pendiente. |

La distinción importa cuando algo falla. Si el selector muestra datos de otro centro, corresponde reparar el tablero. Si el plan solo pedía producir una tabla y nadie recibió la tarea de construir el selector, corresponde corregir el plan. Esa diferencia está formalizada en el [plano de control de Arquitecto y Cerbero](ia-gov/CONTROL-PLANE-V2.md).

## Por dónde empezar

- **Para entender el diseño**, abrí la [arquitectura y el organigrama funcional](ia-gov/ARQUITECTURA-DICIEMBRE-2026.md). Explica quién decide, quién ejecuta y cómo se recupera una misión bloqueada.
- **Para diseñar una misión**, empezá con el [contrato de misión](ia-gov/references/mission-contract-template.md), asigná responsables y dependencias con el [contrato de ejecución](ia-gov/references/execution-contract-template.md) y registrá la evidencia con la [plantilla de control de calidad](ia-gov/references/qa-gate-template.md).
- **Para probar Arquitecto y Cerbero en Codex**, seguí la [guía de activación](ia-gov/ACTIVAR-CODEX-V2.md). Después de comprobar qué perfiles cargó tu entorno, usá los [casos de regresión](ia-gov/tests/control-plane-regression.md) para comparar la conducta observada con la esperada. Cada caso incluye el fallo que busca detectar.

## Mapa del repositorio

El [catálogo IAG](integrations/iag-catalogo/README.md) reúne **31 perfiles en seis divisiones**. Identifica 26 propios y cinco de procedencia externa, incluida una adaptación comunitaria. El prefijo de la división indica quién organiza el equipo. La descripción de cada perfil identifica su origen.

| División | Responsabilidad |
| --- | --- |
| [Dirección y coordinación](ia-gov/) | Interpretar la misión, distribuir responsabilidades, integrar entregables y evaluar su calidad. Incluye a Arquitecto, Cerbero y Graffitero. |
| [Inteligencia de Datos y BI](data-intelligence/) | Coordinar análisis de datos, definir indicadores y construir tableros. Data Management articula el trabajo de los especialistas. |
| [Intelligence Agents](ia-gov-inteligencia/) | Diagnosticar bloqueos de ejecución, revisar permisos y dependencias y evaluar rutas alternativas. |
| [Healthcare](healthcare/) | Aportar especialización en evidencia clínica, innovación y sistemas de salud. |
| [Military Barracks](military-barracks/) | Coordinar revisiones defensivas, reconstruir actividad sospechosa y priorizar hallazgos de seguridad. |
| [Salud y mantenimiento de equipos](system-health/) | Diagnosticar problemas de rendimiento, planificar intervenciones y revisar la estabilidad del equipo. |

Para explorar un agente en detalle, el [paquete de Graffitero](agents/Graffitero/) reúne su definición, capacidades de dirección visual, contratos, adaptadores, ejemplos y pruebas. Permite seguir la diferencia entre el rol del agente, la habilidad que aplica y la herramienta que necesita para producir el resultado.

La [integración de EXECUTIVE DESIGN STUDIO](integrations/executive-design-studio/) incorpora un runtime local de presentaciones editables, memoria incremental privada y un puente de operación bajo demanda con MEREVA. Arquitecto coordina y Cerbero audita. El catálogo de sus nueve perfiles tiene una fuente canónica separada; EDS conserva su identidad independiente. La documentación distingue componentes ejecutables, referencias metodológicas y comprobaciones pendientes del entorno.

## Criterios de diseño

- **Especialización con propósito.** Se suma un agente cuando aporta una capacidad que mejora el resultado. Una tarea simple puede resolverse en un solo paso.
- **Costo y portabilidad.** Se priorizan herramientas existentes, locales o gratuitas cuando sostienen la calidad requerida. Los contratos en Markdown se pueden revisar y versionar con Git.
- **Contexto y autoridad acotados.** Cada participante recibe la información necesaria para su tarea. La persona a cargo conserva las decisiones sobre alcance, recursos y acceso.
- **Trazabilidad.** Cada requisito debe poder seguirse desde el pedido hasta el producto y la evidencia de verificación.

Las atribuciones de los perfiles externos están en el [catálogo](integrations/iag-catalogo/README.md). Sus licencias se conservan en [examples/third-party](examples/third-party/).
