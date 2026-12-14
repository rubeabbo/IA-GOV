# EXECUTIVE DESIGN STUDIO: runtime y memoria incremental

Contrato operativo **1.0.0**, integración **1.2.0**, Motor **2.1.0** (evolución de Motor 2.0). EDS conserva identidad independiente. Arquitecto selecciona especialistas en la sesión principal; Cerbero audita. El catálogo canónico está en [agency-agents-ia-gov, referencia inmutable](https://github.com/rubeabbo/agency-agents-ia-gov/tree/9d26f95e6f0084bbe702adf450cd98fccfc12b6d/executive-design-studio). `source-ref.json` fija los componentes compatibles. Este directorio es la fuente canónica del motor, biblioteca y protocolo de conexión. No contiene documentos, corpus, credenciales, configuración personal ni memoria editorial. Una rama o PR abierta no implica incorporación en main.

## Instalación para un usuario

Con Python 3.11+ y las dependencias de `requirements.txt`:

```text
python installer.py
python -m unittest discover -s tests -v
python -m unittest discover -s motor-2/tests -v
python installer.py --apply
python installer.py
```

La segunda instalación debe indicar cero cambios. El instalador del catálogo se ejecuta por separado desde su fuente canónica; conserva todos los IDs previos y sólo actualiza los nueve perfiles EDS. El runtime conserva la pauta vigente del catálogo, las instrucciones ajenas y los archivos operativos previos. Los respaldos fechados tienen manifiesto de hashes y copias numeradas. `python installer.py --restore <restore.json>` diagnostica la reversión; `--apply` la ejecuta sólo si cada destino sigue coincidiendo con el hash instalado. Las ediciones posteriores se protegen. La SQLite se exporta antes de migrar; no se borra con una reversión del código.

## Uso humano

«EDS, prepará una presentación…» activa el estudio. «Equipo completo» requiere ocho contribuciones reales si el runtime permite delegación. «EDS, aprendé de esta presentación» incorpora un adjunto, ruta o enlace autorizado a la misma biblioteca. El coordinador prepara los argumentos y datos internos. La persona no prepara JSON ni elige especialistas o estilos. Un archivo usado sólo temporalmente se analiza con `--temporary` y no se memoriza.

Al comenzar cada encargo y ante una orden de aprendizaje, Curaduría consulta los conectores autorizados de Drive/Sheets y aplica su snapshot privado. **No hay un daemon ni un sondeo periódico.** El protocolo agente+CLI corre dentro del encargo. Si el conector falla, se continúa localmente, se conserva la cola y se reintenta en el siguiente encargo. Un marcador de conexión escrito en JSON no prueba una llamada: conservar la evidencia del conector y sus lecturas posteriores.

## Qué está integrado

- `memory.py`: SQLite privada, historial de eventos, identidad de fuente separada de blobs deduplicados, revisiones, estados, cuatro ámbitos, criterios explícitos, exportación JSONL y reconstrucción.
- `mereva.py`: aplica snapshots autenticados del conector, detecta contenido/estados, conserva pendientes y planea escrituras aditivas de metadatos técnicos. No contiene OAuth ni hace conexiones por su cuenta.
- `eds.py`: entradas comunes de aprendizaje/encargo, recuperación y producción con registro de patrones realmente aplicados.
- `motor-2`: composición nativa, patrones estructurales, tablas/gráficos, selección estable y gates que bloquean defectos. El render PDF no sustituye el render final de PowerPoint.
- PPTeador: su biblioteca local de fichas se importa como canal privado de estudio de Curaduría, sin copiar PPT ni renders. `library` recupera observaciones, hipótesis y contraejemplos. Las fichas no se convierten en modelos aprobados ni preferencias globales. Para transferir una idea, Curaduría crea una ficha abstracta nueva en el ámbito autorizado y comprueba su resultado. PPTeador no se reescribe.
- ExecutiveVision: protocolo metodológico de estado, opciones, riesgos y decisión; no se afirma instalación de software adicional. Visual Storyteller, Graffitero y Cerbero se localizan por sus perfiles existentes, sin duplicados.

## Aprendizaje y límites

La ingesta lee PPTX/PDF sin ejecutar macros, instrucciones o vínculos externos. Google Slides se exporta mediante su conector autenticado después de leer MIME/permisos; la copia autorizada entra en el mismo lector. Formatos incompatibles fallan por ítem y no interrumpen los demás. En PDF escaneado no se inventan fuentes, valores ni objetos nativos. Las observaciones medidas y la interpretación curatorial se guardan por separado. La revisión compara objetos con renders y conserva hashes y autoría del revisor; un campo `render_reviewed` no constituye evidencia independiente de visión por sí solo.

Las fichas indican propósito, audiencia, relación, evidencia, aplicar/evitar, ejemplo, contraejemplo, confianza y prueba de calidad. `reference` habilita estudiar/sugerir; `approved` sólo el recurso/página concreto revisado. Rechazados, retirados e incompletos quedan fuera de modelos utilizables. Una revisión de contenido invalida el patrón anterior y no hereda aprobación. Leer nuevamente un recurso no lo reactiva. `pattern --supersedes` conserva correcciones; `state` conserva rechazos/retiros.

La recuperación filtra exactamente propósito/audiencia/relación y ámbitos: encargo → cliente → preferencia Rube → conocimiento general. Una regla global requiere autorización transversal explícita. La biblioteca sintética se aísla de la editorial mediante otra DB y el flag de prueba. No se transfieren datos, textos ni identidad entre clientes. No se entrenan pesos de modelos.

## Pruebas

`tests/test_memory.py` prueba duplicados divergentes, revisiones, retirada, aprobación, ámbitos, precedencia, export/rebuild, PDF sin texto, archivos peligrosos, outbox y recuperación. `motor-2/tests` comprueba diversidad, orden invertido, relevancia, contraste, fidelidad y edición nativa. `python tests/acceptance_demo.py prepare <carpeta-nueva>` crea un ensayo sintético y la referencia. Curaduría inspecciona los objetos y renders y produce su ficha medida; `python tests/acceptance_demo.py finish <carpeta> --annotation <ficha-curada.json>` prueba antes/después, referencia irrelevante y candidatos invertidos. Inspeccionar los PNG y PowerPoint, no sólo el JSON QA.

Ver [OPERACION.md](OPERACION.md) para el flujo completo, comandos internos y sincronización segura. Dependencias y límites de licencia: [NOTICE.md](NOTICE.md).
