# MISSION CONTRACT — plantilla v2.0.0

Completar antes de diseñar el grafo. El pedido original sigue siendo la referencia; este documento no le cambia el alcance. Ajustar el tamaño del contrato a la tarea. Omitir campos no aplicables con motivo, no dimensiones esenciales.

## Identificación y autoridad

Misión/versión: [ID y versión]. Responsable humano: [nombre].
Pedido original: [referencia recuperable + formulación literal relevante].
Modificaciones autorizadas: [decisión, origen, fecha; ninguna por defecto].
Fuentes designadas: [ID/ruta, versión, rol como contenido/diseño/datos, acceso comprobado].
Instrucciones vigentes y conflictos: [qué prevalece; decisiones pendientes].

## Resultado final y alcance

Resultado buscado: [para quién, qué uso/decisión permite].
Objeto a entregar: [archivo/servicio/acción concreto; no sólo un beneficio].
Formato, edición, destino y permisos: [lo solicitado y su evidencia de aceptación].
Alcance: [temas/universo, nivel de desarrollo, qué no se pide].
Definition of Done: [propiedades observables y pruebas de finalización].
No confundir entregar una solución con haber demostrado todos sus beneficios esperados.

## Requisitos y procedencia

| ID | Requisito observable | Tipo: producto/proceso | Origen: explícito/fuente/inferido | Evidencia esperada y método de verificación | Criticidad |
|---|---|---|---|---|---|
| R01 | [qué debe existir o funcionar] | [tipo] | [referencia exacta] | [prueba sobre el objeto real] | [esencial/no bloqueante] |

Toda inferencia material se declara propuesta, no decisión del usuario. No convertir preferencias generales en cuotas arbitrarias de páginas, diagramas, palabras o agentes.

## Baseline por modalidad y profundidad

| Dimensión aplicable | Estado/propiedad observada en la fuente | Qué debe conservarse o producirse | Cómo se comprobará |
|---|---|---|---|
| Contenido y profundidad | [explicaciones, pasos, argumentos, evidencia, ejemplos y límites] | [unidades sustantivas dentro del alcance] | [correspondencia fuente → destino, no sólo títulos] |
| Visual/comunicacional | [identidad, recursos, función, ritmo; si se inspeccionó] | [función visual preservada o equivalencia justificada] | [render final contra referencia] |
| Función/interacción/datos | [comportamiento/estructura pertinente] | [requisito] | [prueba] |
| Edición/formato | [tipo de edición requerido] | [archivo nativo/elementos/acceso] | [abrir, editar o comprobar el acceso acordado] |

Las dimensiones no aplicables no obligan a producir contenido extra. Páginas/palabras pueden disparar revisión, pero no demuestran por sí solas exhaustividad o pérdida.

## Hechos, supuestos y decisiones

Hechos dados/verificados: [afirmación, fuente, estado].
Datos a recuperar o derivar: [qué falta y de dónde puede obtenerse].
Supuestos: [inferencia, riesgo y necesidad de confirmación].
Invariantes: [propiedades concretas que no se alteran sin permiso].
Decisiones abiertas/cerradas: [autoridad y efectos].
Faltantes esenciales: [NOT VERIFIED; acción para resolver].

## Paso siguiente

Estado: [propuesto / pendiente de aclaración / listo para auditar].
Arquitecto construye Execution Contract y matriz de cobertura. Cerbero audita el conjunto contra el pedido. Pedir confirmación humana cuando exista una decisión sustantiva pendiente o esté expresamente exigida, no por cada campo formal.

## Anexo: preservación de intención (diciembre 2026)
Por componente: ID, baseline/version, modalidad REPLICAR/TRASLADAR/ADAPTAR/OPTIMIZAR/CREAR, objeto mutable, operación permitida, invariantes, prueba comparativa y procedencia de autorización. Registrar explícitamente cualquier dato o permiso desconocido. Arquitecto conserva interpretación y diseño de ejecución; ninguna tarea local tiene autorización para reinterpretar el mandato.
