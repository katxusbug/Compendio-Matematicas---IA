[Linux Mint]

Espero de todo corazon que aquellos que busquen un lugar donde consultar algo sobre matematicas, sean estudiantes, investigadores, amateurs, niños curiosos encuentren en este humilde repositorio, el documento que andan buscando: UN COMPENDIO COMPLETO DE TODAS LAS MATEMATICAS. EN PDF, LATEX Y MARKDOWN.

Necesitaras la herramienta pandoc para convertirlo a .docx o .pdf. 
Usando el archivo preparar_pandoc.py podras preparar el .md para su formato con LaTeX.
El archivo es demasiado grande (2841 paginas) como para ser abierto por google docs, git hub o cualquier otro metodo online freemium. 
En mi ordenador no puedo abrirlo a no ser que cierre todo.

He de avisar que pese a mis esfuerzos, quizas me haya salido mal la edicion o que falten formulas.
Lo he editado como he podido.

PARA CONVERTIRLO A DOCX -> EJECUTAR EN BASH:

$ python preparar_pandoc.py todas_las_matematicas.md

$ pandoc todas_las_matematicas_pandoc.md \
  -f markdown+tex_math_single_backslash+tex_math_dollars \
  -t docx \
  --standalone \
  -o todas_las_matematicas.docx

PARA CONVERTIRLO A PDF - >

1. Requisitos
Necesitas tener instalados:
- Python 3.
- Pandoc.
- XeLaTeX (incluido en distribuciones como TeX Live o MiKTeX).

-> Comprueba su disponibilidad desde bash:

$ pandoc --version

$ xelatex --version

$ python --version

-> Ejecutar en bash:
 
 --- preparar_pandoc.py y preparar_pdf.py han de estar localizados en la misma carpeta donde se ejecuta todo ---
 
$ python3 preparar_pdf.py todas_las_matematicas.md --keep-tex


IMPORTANTE:

Esto no es ningun gran proyecto ni nada perfecto ni mucho menos, esta hecho con IA y puede fallar en muchos aspectos.
La intencion era llegar a profundizar en todo cuanto pudiera para evitar que terceras personas se pasaran, como yo, años buscando algo asi.
Los libros de texto nunca me han supuesto una ventaja, son lentos, caros, y tardan meses en llegar.

Con el tiempo he descubierto a muchisima gente y muchos casos de personas que sienten curiosidad por las matematicas.
Existen muchos videos de "niveles de las matematicas": esto es una expansion de esa idea (llevada al extremo).

Espero que sirva de inspiracion para futuras mentes curiosas y pueda alimentar el talento de alguien que no se puede permitir una educacion de calidad.

PS: Dada la extension y que el equipo de OpenAI probablemente bloquee la posibilidad de volver a este proyecto, no he podido añadir demostraciones.
    Sois libres de añadirlas si quereis. El repo es publico.
