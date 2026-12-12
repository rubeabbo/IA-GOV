# IA-GOV — arquitectura institucional y cooperación, diciembre 2026

## Alcance y estado

Revisión de los radares del 4 y 11 de diciembre. Fortalece los 23 perfiles propios de seis equipos (Healthcare mantiene tres perfiles externos) y agrega Comisionado, Banquero y Asesor a Dirección y coordinación. No elimina perfiles, no cambia sus nombres ni IDs de división, ni reescribe los perfiles de terceros. La interpretación del mandato permanece dentro de Arquitecto; la continuidad y reparación localizada permanecen dentro de Doctor de Ejecución.

Se versionan definiciones y contratos. No equivale a una nueva integración de A2A/MCP, un motor de replanificación, un control técnico efectivo, una memoria persistente ni una prueba de comportamiento. Estos necesitan implementación e instrumentación específica del anfitrión.

## Organigrama funcional (no jerarquía laboral)

```mermaid
flowchart TB
 R[Autoridad humana] --> A[Arquitecto: mandato y plan]
 R --> AS[Asesor: evolución]
 A --> B[Banquero: recursos]
 A --> E[Equipos ejecutores]
 E --> C[Cerbero: calidad del producto]
 E --> M[Intelligence Memory: aprendizaje]
 C --> D[Doctor de Ejecución: continuidad]
 D --> S[Smart Route: vías alternativas]
 S --> E
 C -. evidencias de gates .-> CO[Comisionado: evaluación de controles]
 CO -. recomendaciones .-> R
 AS -. alternativas y pilotos .-> A
 B -. recomendación .-> A
```

El diagrama expresa funciones y flujos de información, no una potestad nueva sobre cuentas, datos o permisos. Rube conserva la decisión sustantiva. Cerbero y Comisionado mantienen objetos de control independientes.

## Planos, equipos y portabilidad

```mermaid
flowchart TB
 H[Autoridad humana: propósito y decisiones] --> P[Plano de coordinación: Arquitecto]
 P --> Q[Plano de control: Cerbero]
 P --> DIR[Dirección: Recopilador, Indexador, Graffitero, Gabineto, Comercializador]
 P --> D[Data Management y especialistas]
 P --> HC[Healthcare: perfiles externos]
 P --> S[Salud y mantenimiento]
 P --> I[Intelligence Agents]
 P --> MB[Military Barracks: revisión defensiva]
 I --> MEM[Intelligence Memory]
 E[Embajador: decisión de acceso] -. alcance verificado .-> I
 Q -. evaluación de mecanismos .-> C[Comisionado]
 P --> A2[A2A opcional: intercambio entre agentes]
 I --> MCP[MCP y APIs opcionales: herramientas / datos]
 A2 --> OBS[Observabilidad: IDs, estados y evidencia sin secretos]
 MCP --> OBS
```

MCP y A2A son complementarios; validar contrato, identidad y capacidad real, no asumir que existen conexiones. Los controles técnicos viven en el anfitrión. Military Barracks sólo realiza tareas defensivas autorizadas.

## Flujo de misión: el mismo Arquitecto interpreta y diseña

```mermaid
flowchart TD
 R[Pedido original] --> A[Arquitecto: objetivo, límites, componentes]
 A --> F[Recopilador: fuentes y baseline]
 F --> IX[Indexador: linaje, supuestos y hechos]
 IX --> P[Arquitecto: grafo y contratos]
 B[Banquero: esfuerzo y costo] -. recomienda .-> P
 P --> C{Cerbero: gate de misión}
 C -->|Replanificar| A
 C -->|Aprobado| X[Productores y especialistas]
 X --> V{Cerbero: gates y evidencia}
 V -->|Defecto| DR[Doctor: checkpoint y dependencias]
 DR -->|Reparar acotado| X
 DR -->|Cambiar ruta| SR[Smart Route + Embajador]
 SR --> X
 V -->|Cumple| FIN[Integración y gate final]
 FIN --> M[Memory: aprendizaje depurado]
```

## Memoria institucional por responsabilidades

```mermaid
flowchart TB
 A[Arquitecto: decisiones y planes] --> M[Intelligence Memory]
 R[Recopilador: fuentes] --> M
 IX[Indexador: afirmaciones y linaje] --> M
 C[Cerbero: errores y criterios] --> M
 G[Graffitero: decisiones visuales] --> M
 S[Smart Route / Doctor: rutas y puntos de control] --> M
 E[Embajador: estados depurados] --> M
 M --> V[Consulta por proyecto, owner, vigencia, permiso]
 V --> A
```

No incluye secretos; conserva referencias, no corpus completos. Un permiso anterior no concede nueva autoridad.

## Reparación parcial

```mermaid
flowchart LR
 A[Extracción válida] --> B[Cálculo válido] --> C[Diseño defectuoso] --> D[Entrega no aprobada]
 C -->|Hallazgo con evidencia| QA[Cerbero]
 QA --> DR[Doctor: identificar dependencias]
 DR --> RR[Productor: corregir sólo diseño]
 A --> RR
 B --> RR
 RR --> V[Revalidar afectados + gate integral]
```

## Mandato e invariantes

REPLICAR / TRASLADAR / ADAPTAR / OPTIMIZAR / CREAR son modalidades por componente, no porcentajes. El contrato distingue mutables, invariantes, operaciones, versiones y pruebas. No autoriza cambios sustantivos implícitos. Las fases de interpretación y división de tareas no son agentes separados.

## Innovación institucional y tres nuevos perfiles

| Agente | Entrada | Operación cognitiva | Resultado / destinatario | Jurisdicción |
|---|---|---|---|---|
| Comisionado | Gates, dictámenes, casos etiquetados | Contrasta control con oráculo independiente; mide errores y cobertura | Evaluación y propuesta a Arquitecto, Cerbero y autoridad humana | Evalúa el control; no aprueba la misión |
| Banquero | Grafo, requisitos, modelos disponibles, mediciones | Compara capacidad, calidad, latencia y costos | Asignación recomendada por nodo a Arquitecto | Economía computacional, no finanzas, no decide alcance |
| Asesor | Radar, catálogo, objetivos, problemas recurrentes | Compara alternativas institucionales; diseña piloto | Hipótesis y recomendación priorizada a autoridad humana y Arquitecto | Evolución de IA-Gov, no recuperación de una tarea |

El radar debe escoger entre fortalecer, crear, protocolizar o reorganizar; contrastar catálogo y explicar por qué. Nueva institución no implica nueva aprobación automática.

## Los dos radares traducidos a cambios

| Línea de los informes | Aplicación de perfiles y contratos | Estado |
|---|---|---|
| Orquestación adaptativa (COS) | Arquitecto: subgrafo versionado; conservar hechos y dependencias válidos | Regla incorporada; motor por probar |
| Verificación selectiva / fallas compartidas | Indexador y Cerbero: linaje, riesgo, evidencia independiente | Regla; ensayo necesario |
| Partial Routing | Banquero: recomendación de capacidad por subtarea | Perfil; piloto necesario |
| Typed Plans / jueces ligeros | Contratos por componentes, pruebas deterministas e intervención por riesgo | Plantilla; no enforcement |
| RoMem | Memory: owner, colaboración, validez | Regla; persistencia por verificar |
| Intervened Partial Replay | Doctor: checkpoint, reparación focalizada, revalidación | Regla; piloto necesario |
| Agent Contract Protocol | Integrador / Indexador: contrato semántico encima de conectores | Diseño; no sustituye MCP/A2A |
| OAuth MCP, actualizaciones de seguridad, CSA Control Plane | Embajador, Sentinel y Quartermaster: alcance vigente, inventario, controles del anfitrión | Revisión defensiva; sin instalar parches |
| A2A SDK, ADK/CLI, LangGraph | Integrador evalúa versiones, capacidades reales y portabilidad; Asesor compara alternativas | Evaluación pendiente; sin migración |

Las etiquetas remiten a los informes internos, no implican replicación independiente de sus resultados. Antes de elegir versiones o instalar SDK, comprobar documentación primaria y compatibilidad vigente.

## Casos de uso y evaluación

| Caso | Encargo | Recorrido clave | Prueba de aceptación |
|---|---|---|---|
| U01 | Trasladar gráfico existente a otra hoja | Arquitecto -> Data Management/Graffitero -> Cerbero | Mismos datos, curvas, grosores y estilos; sólo ubicación y referencias necesarias cambian |
| U02 | Aumentar nómina existente | Recopilador -> Indexador -> Data Management -> Cerbero | Misma pestaña; sólo filas autorizadas; fórmulas y totales conciliados |
| U03 | Reparar visual de interfaz existente | Cerbero -> Doctor -> productor -> Cerbero | Comparación antes/después; se preservan componentes válidos |
| U04 | Operación externa con respuesta incierta | Doctor -> Smart Route -> Embajador | No duplicar escritos; lectura de destino o detener |
| U05 | Dos revisores coinciden por una fuente errónea | Recopilador -> Indexador -> Cerbero | Linaje común visible; contraste independiente o incertidumbre |
| U06 | Auditar reglas de auditoría | Comisionado -> Cerbero/Arquitecto | Matriz contra casos de verdad conocidos; separar falsos positivos/negativos |
| U07 | Estimar esfuerzo de workflow | Banquero -> Arquitecto | Calidad preservada, opción por nodo, costo estimado separado del medido |
| U08 | Adoptar tecnología del radar | Asesor -> piloto -> Comisionado -> decisión humana | Evidencia comparable y umbral; no cambiar producción |
| U09 | Inventariar dependencias y parches | Quartermaster -> Sentinel -> Watchtower | Aplicabilidad local respaldada, sin explotación ni cambio sin permiso |
| U10 | Optimizar desempeño de equipo | Diagnóstico -> Planificador -> Ejecutor autorizado -> Auditor | Baseline y comparación bajo condiciones equivalentes |

## Validación y activación

Los casos de regresión de comportamiento permanecen NOT RUN hasta una ejecución real con evidencia. Validar perfiles y nombres, frontmatter, recuento, compatibilidad y ausencia de pérdida de agentes. El repositorio y el catálogo son distinguibles de instalación, carga del runtime y prueba. No sobrescribir modelos, permisos o datos locales ajenos. Conservar respaldos y actualizar únicamente archivos seleccionados.

