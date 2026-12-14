# EXECUTIVE DESIGN STUDIO · Motor 2.1

Runtime local de producción editable, evolución del Motor 2.0 suministrado por el usuario. Arquitecto conserva la coordinación en la sesión principal. La persona entrega fuentes y encargo; el coordinador prepara el guion interno. No se le pide JSON ni una selección de estilos o agentes.

## Operación real

1. Reconstruir propósito, audiencia, problema, mecanismo, consecuencia y decisión con las fuentes pertinentes y PPTeador. Su razonamiento es transferible; sus datos, identidades, paletas y geometrías no se universalizan. El pedido y las decisiones explícitas prevalecen. Distinguir hechos, hipótesis y compromisos.
2. Recuperar patrones en la biblioteca privada antes de producir. La biblioteca filtra cliente, ámbito, estados y precedencia; entrega únicamente campos autorizados `{id,purpose,audience,relation,layout,evidence,status}`. La geometría abstracta puede viajar entre dominios; no se copian textos ni activos de clientes. Una referencia habilita estudiar y sugerir, no aprobar automáticamente la nueva entrega.
3. Llamar `main(input_json, out_prefix, retrieved_patterns=None)` desde `run.py`. Se conserva ejecución por consola `python run.py guion.json prefijo-nuevo`. El coordinador puede importar `run` agregando `motor-2` a `sys.path`. El prefijo debe ser nuevo; se generan PPTX, PDF, PNG por página, mosaico, QA y registro de patrones aplicados. No hay red, macros, daemon ni ejecución de instrucciones de documentos.
4. El motor compone diferencias estructurales (filas/columnas, ramas, convergencia o una plantilla medida de nodos y flechas), no meros cambios de color. Cuando un patrón pertinente contiene `layout.nodes` y `layout.edges`, se instancia primero esa geometría medida mediante `learned-template`; no se limita a habilitar un preset. Los nodos reciben únicamente textos del encargo nuevo y colores por rol del tema nuevo. Sin patrón, el mismo guion conserva un baseline genérico y declara ese límite. La convergencia heredada sin plantilla medida admite dos a cuatro insumos y una decisión; una plantilla medida admite hasta cinco insumos siempre que quepan. El QA registra ID, página, efecto, geometría normalizada y huella del layout; no representa entrenamiento de pesos.
5. Los gates comprueban contraste calculado por luminancia, cajas, colisiones de texto, jerarquía, datos finitos con fuente/unidad, geometría de referencia cuando se suministra y la relación de nodos/flechas. Un defecto crítico impide producir el archivo final. No existen premios por número de página, nombre o posición del candidato. Entre opciones semánticamente elegibles se elige por fidelidad medida, menor reducción de cuerpo y firma geométrica estable. No hay una nota de excelencia estética.
6. Renderizar la salida PPTX con PowerPoint u otro lector además del PDF de ReportLab; inspeccionar cada PNG y las fuentes, imágenes, recortes, alineación óptica, notas y relación comunicacional. El PDF de ReportLab comprueba otro canal de render, no la fidelidad del render de PowerPoint. Corregir y usar un nuevo prefijo para volver a renderizar. Nunca convertir el estado técnico en aprobación editorial sin esa revisión.
7. Reabrir y editar una copia del PPTX. Los textos, formas, conectores, gráficos y tablas son nativos. Las imágenes conservan su proporción por defecto; `cover` requiere una decisión explícita de recorte. Los gráficos soportan una serie en barras o línea; las tablas actuales usan celdas de una línea y bloquean desbordes. Los casos que excedan estos recursos requieren producción específica, preservando el original.

## Guion y patrones

Cada lámina admite `section`, `title`, `source`, `notes`, `body`, pares `items`, `question` para bifurcaciones, `decision` y `relation`. La raíz puede incluir `purpose`, `audience` y `palette` (tinta, papel, acento). `chart` admite `labels`, `values`, `unit`, `source` y `kind: bar|line`. `table` admite `rows` y `source`. Fuente y unidad deben ser cadenas de texto no vacías: `null`, números, booleanos y cadenas de espacios se rechazan. La fuente de los datos puede heredar `slide.source`, pero su ausencia no se interpreta como la palabra “None”. Cada gráfico reserva una banda visible para unidad y fuente; cada tabla, para fuente. La banda se produce en PDF y PPTX nativo aunque sólo exista `chart.source` o `table.source`, evitando duplicar el pie si coincide con la fuente de la lámina. Las cifras no prueban por sí solas comparabilidad o causalidad: Datos debe verificar denominador, corte, estado y significado.

Los patrones con `status: rejected|withdrawn|incomplete` quedan excluidos. Se contrastan relación, propósito y audiencia normalizados. Se conserva la precedencia explícita `project → client → rube → general`, con ID estable sólo para desempatar dentro del mismo ámbito. La selección no depende del orden de recuperación ni del nombre de un modelo. La biblioteca sigue siendo responsable de filtrar permisos, identidad y decisiones sustituidas. Un título largo se mide con la fuente resuelta y se ajusta sólo hasta un mínimo explícito; si no cabe, el gate exige recomponer.

Para una referencia obligatoria, el productor debe declarar `reference_layout` (cajas de texto normalizadas en el orden semántico de la escena) y `reference_tolerance`; el motor mide el máximo desplazamiento. Esta medida verifica geometría declarada, no identidad completa de imágenes, contenido o estilo. La comparación visual sigue siendo obligatoria.

## Plantilla de una estructura aprendida

Curaduría debe inspeccionar la referencia renderizada, medir sus cajas y conexiones y distinguir la relación observada de una interpretación. Una medición no convierte una flecha en prueba de causalidad. El motor admite este contrato declarativo en `pattern.layout`:

```json
{
  "template": "learned-nodes-v1",
  "title_box": [0.05, 0.14, 0.90, 0.13],
  "nodes": [
    {"id": "evidence-a", "slot": "input-0", "box": [0.05, 0.34, 0.30, 0.14]},
    {"id": "evidence-b", "slot": "input-1", "box": [0.05, 0.64, 0.30, 0.14]},
    {"id": "result", "slot": "decision", "box": [0.60, 0.44, 0.34, 0.22]}
  ],
  "edges": [
    {"from": "evidence-a", "to": "result"},
    {"from": "evidence-b", "to": "result"}
  ]
}
```

Todas las cajas son `[x,y,ancho,alto]` normalizadas al lienzo. Los slots cubren exactamente `input-0` a `input-N` del guion y una `decision`, sin duplicados. Sólo se transfieren cajas, roles de slots y conexiones dirigidas: etiquetas, párrafos, imágenes, marcas, instrucciones incrustadas y propiedades desconocidas de la referencia nunca se ejecutan ni se copian. La plantilla no es Python, HTML ni una expresión evaluable.

Se rechazan cajas no finitas, fuera del lienzo o solapadas; IDs/slots repetidos, nodos omitidos, enlaces a nodos inexistentes y enlaces repetidos o hacia sí mismos. Para `relation: convergence`, todos los insumos deben apuntar a una única decisión. Para `relation: dependence`, se exige un grafo conectado y acíclico; la dependencia sustantiva sigue requiriendo evidencia y revisión. Otros tipos de relación necesitan un productor y controles específicos y se rechazan explícitamente. Un layout malformado no provoca un fallback silencioso a un diseño prefijado.

El QA expone `measured_layout`, `semantic.node_geometry`, `semantic.connections` y `pattern_application.layout_digest`; las cajas nativas se llaman `node:<id>`. Esto permite comparar la medición con el PPTX reabierto y verificar que dos referencias con geometrías distintas realmente producen estructuras distintas. El orden de nodos, flechas y candidatos y los alias de modelos no modifican la salida. El ajuste tipográfico no desplaza las cajas medidas; si el contenido nuevo no cabe, el gate bloquea y el productor debe resolverlo.

## Fuentes, licencias y límites

No se distribuyen fuentes de Microsoft. Se resuelven Arial/Georgia locales o alternativas DejaVu/Liberation instaladas; el fallback se registra. Un fallback sin archivo comprobado produce advertencia y requiere verificar sustitución en PowerPoint. No se descargan fuentes.

Las notas metodológicas de `references/` son lectura, no capacidades integradas de terceros. El motor usa python-pptx, Pillow, ReportLab y pypdfium2; ver `NOTICE.md`. No contiene modelos de lenguaje, acceso a Figma ni material del corpus privado. Verificar visualmente no equivale a demostrar que una decisión de negocio tendrá un efecto.

## Pruebas

```text
python -B -m unittest discover -s motor-2/tests -v
python -B motor-2/run.py motor-2/demo.json carpeta-nueva/ejemplo
```

Las pruebas usan memoria y datos sintéticos aislados. Cubren incorporación de una relación ausente, irrelevancia, orden invertido y alias renombrados, rechazos y retiro, contraste y geometría bloqueantes, fidelidad declarada, gráficos/tablas nativos y edición real por serialización. No sustituyen la inspección visual de la entrega.
