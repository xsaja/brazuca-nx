# Portar un FIFA de Xbox 360 a la Switch: lo que aprendió este port

*[English](fifa-360-porting-guide.md)*

Esta guía es para quien quiera llevar otro FIFA de Xbox 360 a la Nintendo Switch, desde cero o con un port ya empezado. Reúne lo
que brazuca-nx (*2014 FIFA World Cup Brazil*) descubrió entre el 2026-12-05 y el 2026-12-27: 72 pruebas numeradas, la mayoría en una
consola real, con las cifras que guardaron sus registros.

Trata de lo que tiene de especial un FIFA. Los pasos generales están en otros documentos (en inglés), enlazados donde hacen falta:

| Para | Lee |
| --- | --- |
| Empezar cualquier port de Xbox 360 sobre esta base | [porting-a-360-game-prompt.md](porting-a-360-game-prompt.md) |
| Pasar un port existente a esta base | [rebasing-a-port-prompt.md](rebasing-a-port-prompt.md) |
| Compilar para PC y Switch | [building.md](building.md) |
| Todos los hallazgos de este juego, día a día | [wc14-notes.md](wc14-notes.md) |

**Qué tan segura es cada cosa.** Aquí solo se portó un FIFA, así que cada consejo lleva una etiqueta:

- **[consola]** medido o visto en una Switch real;
- **[PC]** visto o probado solo en la versión de PC;
- **[probable]** esperable en otros FIFA, sin comprobar.

Las direcciones del juego (`sub_8236F1C0`) son las de este título con su actualización 1. Están para poder seguir el código fuente.
**En cualquier otro juego son incorrectas**; la sección 11 explica cómo encontrar las mismas funciones.

## Contenido

0. [Empieza aquí](#0-empieza-aquí)
1. [Cómo funciona un FIFA por dentro](#1-cómo-funciona-un-fifa-por-dentro)
2. [Antes de tocar código](#2-antes-de-tocar-código)
3. [Del primer arranque a un partido](#3-del-primer-arranque-a-un-partido)
4. [Errores gráficos: qué ves, por qué pasa y cómo se arregla](#4-errores-gráficos-qué-ves-por-qué-pasa-y-cómo-se-arregla)
5. [Medir bien](#5-medir-bien)
6. [Rendimiento](#6-rendimiento)
7. [Sonido](#7-sonido)
8. [GPU, dock y portátil](#8-gpu-dock-y-portátil)
9. [Cuelgues y cierres](#9-cuelgues-y-cierres)
10. [Lo que no funcionó](#10-lo-que-no-funcionó)
11. [Llevarlo a otro FIFA](#11-llevarlo-a-otro-fifa)
12. [Mandos, partidas, idiomas y contenido bloqueado](#12-mandos-partidas-idiomas-y-contenido-bloqueado)
13. [Publicarlo](#13-publicarlo)
14. [Anexos](#14-anexos)

---

## 0. Empieza aquí

### El resultado, en una tabla

Relojes de fábrica (CPU a 1020 MHz), 720p, una consola. En la Xbox 360 el partido corre a 30 pasos por segundo; 30 es la velocidad
completa.

| | Sesión 57 (24 dic) | Sesión 66 (26 dic) | Sesión 70 (27 dic) | Sesión 69 (27 dic) |
| --- | --- | --- | --- | --- |
| Modo | portátil | portátil | portátil, memoria rápida | dock |
| Imagen | 60,0 fps | 59,4 fps | 60,0 fps | 59,7 fps |
| **Pasos del partido por segundo** | **25,25** | **29,51** | **29,84** | **29,96** |
| Pasos de más de 33 ms | 86 % | 24 % | 11 % | 8 % |

Mira juntas la segunda y la tercera fila: **la imagen iba a 60 fps desde el principio y el partido no iba a velocidad completa.** Es
lo más importante de esta guía (sección 5).

### Por dónde leerla

**Si empiezas de cero:** secciones 1 y 2, y luego la 3 con tu versión al lado. Lee la 4 la primera vez que algo salga negro. Prepara
las mediciones de la sección 5 *antes* de optimizar nada.

**Si ya tienes un port funcionando:** ve a tu síntoma.

| Qué ves | Ve a |
| --- | --- |
| Se cierra o queda en negro antes de los menús | [3](#3-del-primer-arranque-a-un-partido) |
| Césped negro, gradas negras o vacías, uniformes negros o equivocados, letras que faltan | [4](#4-errores-gráficos-qué-ves-por-qué-pasa-y-cómo-se-arregla) |
| Va a 60 fps, pero parece cámara lenta | [5](#5-medir-bien) y luego [6](#6-rendimiento) |
| Va lento solo en los primeros planos de las gradas | [6.6](#66-las-gradas-en-cámara-lenta-un-retraso-del-mando) |
| Chasquidos o cortes en el sonido | [7](#7-sonido) |
| Va peor tras una instalación limpia que en tu propia tarjeta | [13](#13-publicarlo) |
| Se congela a los minutos y la música sigue | [9](#9-cuelgues-y-cierres) |

### Lo que cuesta

En una PC de escritorio. Tómalo como una idea aproximada.

| Paso | Tiempo |
| --- | --- |
| Compilar el generador de código | unos 10 min |
| Generar el código del juego (unas 114.000 funciones) | de 30 a 50 s |
| Procesar el código generado (`tools/post_codegen.py`) | de 48 a 88 min |
| Primera compilación completa para PC | unos 60 min |
| Primera compilación para Switch | 32 min |
| Versión instrumentada para una sesión de PGO | 37 min |
| Versión final con PGO + LTO | de 29 a 45 min |

El NRO terminado ocupa 145 MB. Los archivos generados más grandes necesitan 2,4 GB de memoria cada uno al compilarse: haz dos a la
vez, no ocho. Y un solo trabajo pesado a la vez.

**Lo más caro es una prueba en consola**, porque hace falta que alguien juegue veinte minutos. Junta varios cambios en una versión, da
a cada uno su propio interruptor y su propia línea en el registro, y compáralos dentro de una misma sesión (sección 5).

---

## 1. Cómo funciona un FIFA por dentro

### Dos relojes

| Qué | Ritmo | Quién lo hace |
| --- | --- | --- |
| El partido (jugadores, balón, reglas) | **30 pasos por segundo** | el hilo principal del juego |
| La imagen durante el juego | 60 cuadros por segundo, dibujados entre dos pasos | otro hilo |
| Cinemáticas, repeticiones, tomas abiertas | 30 cuadros por segundo, a petición del propio juego | el mismo |
| El reloj del partido | sigue los pasos, no el tiempo real | |

Lo dicen los propios ajustes del juego: `AI_RUN_AT_30HZ = 1`. Un hilo pide un paso cada 33,3 ms. Si el anterior sigue en marcha cuando
ya pasó su tiempo, **el partido pierde tiempo; la imagen no**. Los jugadores se mueven a 60 fps en cámara lenta.

Así que el presupuesto que importa no son 16,7 ms por cuadro. Son **33,3 ms por paso del partido**.

### Los hilos

Según el perfilador, en puntos de un núcleo (100 = un núcleo entero), en dock y jugando. El juego puede usar los núcleos 0 a 2; el
núcleo 3 se comparte con el sistema.

| Hilo | Carga | Notas |
| --- | --- | --- |
| Hilo principal: el partido | 67 | es el límite; su tiempo se reparte en cientos de funciones |
| Hilo de cuadros: prepara la imagen | 46 | llama al limitador de cuadros y a Swap; **no es el hilo principal** |
| Dos trabajadores | 36 + 36 | movimiento de los jugadores, animación |
| Hilo de sonido del juego | de 28 a 33 | mezcla en bloques de 256 muestras, 187,5 por segundo |
| Hilo de dibujo (nuestro) | 21 | |
| Interfaz: marcador y mensajes | 9 | va con su propio reloj |
| Etapa de comandos (nuestra) y decodificador XMA | 8 + 7 | núcleo 3 |

Durante un partido, los tres núcleos del juego están casi llenos. Por eso las prioridades importan tanto como la velocidad.

### Los archivos

- De `data0.big` a `data7.big`: archivos BIG4 de EA, legibles tal cual.
- `datax.big`: los shaders, los scripts de Lua del dibujo y los ajustes. Es el único cifrado;
  [tools/wc14_datax.py](../tools/wc14_datax.py) lo abre a partir de tu propia copia del juego, si tienes su clave: es del juego y
  aquí no se incluye. Se puede compilar sin ella, porque una sesión en la PC también recoge los shaders.
- Un archivo por idioma para la narración (592 MB el de inglés).
- Vídeos en VP6, no en WMV: los arreglos hechos para juegos con WMV no sirven.
- Dos módulos de código aparte (`.xex.dll`), que se cargan con el juego en marcha.

---

## 2. Antes de tocar código

Anota estas seis cosas el primer día. Cada una nos ahorró o nos costó días.

1. **Todas las ediciones del disco.** Este juego tiene cuatro, con identificadores y versiones distintos. Descifrados, sus
   `default.xex` son *iguales byte por byte*: una sola versión sirve para todos. Compara las imágenes descifradas, nunca los
   archivos. Dos de las cuatro han corrido en la consola; las otras dos solo se compararon.
2. **La actualización del título, y decídelo ya.** La TU1 no es un parche pequeño: es el programa enlazado de nuevo. **El 99 % de las
   palabras del código cambió de lugar.** Hay que rehacer cada dirección, cada enganche y cada perfil. Cambiarnos después nos costó
   herramientas nuevas, cerca de un día y otra sesión de entrenamiento. Empieza por el ejecutable actualizado.
3. **Cada disco necesita su propio `default.xexp`.** Los cuatro dan la misma imagen final, pero el parche va firmado para un disco. Con
   el equivocado, el cargador dice "XEX patch signature hash doesn't match base".
4. **La versión del XDK** (aquí 2.0.21250). Decide cómo está organizado el dispositivo de Direct3D, que el dibujo lee a mano.
   [xdk-versions.md](xdk-versions.md) y [xdk-notes.md](xdk-notes.md) recogen las conocidas.
5. **Módulos aparte.** La Switch no puede cargar una DLL en marcha. Cada uno necesita su propia generación de código y se enlaza dentro
   del NRO.
6. **Dónde están los shaders.** En este juego no hay ninguno en el ejecutable: `tools/renut_shader_dump.py` encuentra 0. Los 455 (154 de
   vértices y 301 de píxeles) están dentro de `datax.big`, y los 455 que capturamos jugando eran los mismos. Leerlos del archivo
   ahorra las sesiones de captura, pero necesita su clave; esas sesiones, no.

Dos cosas más antes de calcular el espacio: el juego crea en su unidad de caché un archivo de repeticiones de **1 GB** en el primer
arranque, y en la microSD ocupa un gigabyte de verdad. Los archivos del disco son 5,6 GB.

---

## 3. Del primer arranque a un partido

Los obstáculos, en el orden en que aparecieron. Las fechas muestran lo rápida que puede ser esta parte: el primer arranque en PC fue
el 6 de diciembre y el primer partido en la Switch, el 7. Lo lento vino después.

| # | Síntoma | Causa | Arreglo |
| --- | --- | --- | --- |
| 1 | Se cierra unos 15 s después de empezar, al llamar a una dirección fuera del programa | Un módulo sin código recompilado | Generar cada `.xex.dll` como un módulo propio **[PC]** |
| 2 | La misma llamada falla más tarde, en otra dirección | Funciones que solo nombra una tabla de punteros del módulo | `tools/dll_pointer_scan.py` encontró 17 **[PC]** |
| 3 | Una llamada virtual a través de un objeto sin tabla | No existía la unidad `cache:` | Montar una carpeta como `cache:` antes de que empiece el juego ([wc14_cache_drive.cpp](../app/src/wc14_cache_drive.cpp)) **[PC]** |
| 4 | Cierre en el primer bloqueo de una textura | En este XDK esas funciones reciben un argumento más, sin usar | Enlazar la variante de los enganches con el argumento extra **[consola]** |
| 5 | Todo negro, sin cierre | La tabla de shaders de la versión de Switch estaba vacía | Rehacerla desde la extracción y detener la compilación si no tiene todos los shaders (455) **[consola]** |
| 6 | Sin jugadores en los menús y cierre al cargar un ejercicio | El procesado se había pasado dos veces sobre el mismo código y quitó un valor en uso | Partir siempre de código recién generado, o restaurarlo antes **[consola]** |
| 7 | Congelado tras un minijuego | El juego espera un grupo de consultas de oclusión que nadie responde | Responder cada bloque del grupo, con su separación **[consola]** |
| 8 | Uniformes, gradas o césped negros | La CPU lee una imagen que hizo la GPU | Sección 4 |

**Consejos que nos habrían ahorrado tiempo:**

- Comprueba toda la cadena de compilación con un NRO que aún no pueda dibujar. El nuestro estuvo listo el segundo día.
- Usa la GPU emulada en la PC para llegar a los menús antes de que funcione tu propio dibujo. Enseña qué fallos son de la CPU y cuáles
  del dibujo.
- Escribe un script que pulse los botones hasta un partido. **Comprueba que llegó**: uno nuestro pasó 15 minutos en un ejercicio de
  entrenamiento mientras creíamos que comparaba un partido. La prueba es que avance el reloj del tiempo.
- Tras cualquier cambio en las listas de funciones, asegúrate de que las llamadas llegan al código nuevo. Una función llamada
  directamente no pasa por su enganche hasta que se generan de nuevo quienes la llaman: `tools/hooks_bypassed.py` lista esas llamadas.

---

## 4. Errores gráficos: qué ves, por qué pasa y cómo se arregla

**Primero, la regla: cuando algo sale negro, comprueba si la CPU está leyendo una imagen que hizo la GPU.** Este motor lo hace con los
uniformes, el público y la luz del estadio. En la Xbox 360 ambas comparten la memoria, así que allí no cuesta nada. Si tu dibujo deja
esas imágenes en la GPU, la CPU encuentra ceros y el juego construye con ellos una textura negra.

Más abajo, "resolve" es el paso de la Xbox 360 que copia una imagen de la memoria propia de la GPU a la memoria principal.

### En la Switch, con este dibujo

| Qué ves | Por qué | Arreglo |
| --- | --- | --- |
| **Césped negro y estadio oscuro**, con los jugadores bien iluminados | El juego dibuja muestras de luz mientras carga el partido y la CPU hace con ellas el mapa de luz del estadio. Leía ceros | Escribir la imagen resuelta en la memoria del juego cuando la CPU bloquea esa textura: `wc14_resolve_writeback` **[consola]** |
| **Uniformes negros** | Cada uniforme se compone en un destino de 1024x1024, se resuelve y lo comprime la CPU | Devolver ese tamaño: `wc14_resolve_readback_sizes` (`1024x1024,256x256`) **[consola]** |
| **Gradas negras** donde va el público | Lo mismo con la imagen de 256x256 del público | El segundo tamaño del mismo ajuste **[consola]** |
| **Uniformes morados** | Rojo y azul cambiados en esa copia | Volver a cambiarlos cuando el destino se creó con la vista invertida **[consola]** |
| **El uniforme de otro equipo** | Se reutilizaba la copia de uno visto antes | No ceder nunca un destino de ese tamaño y volver a leerlo si se saltó **[consola]** |
| **Una copia del nombre a mitad de tamaño sobre la camiseta y el cuello roto** | No se copiaban las versiones pequeñas de la textura (sus niveles de mip) a su lugar | Copiar cada nivel a su sitio, con su propia organización **[consola]** |
| **Asientos y algún aficionado, pero sin público** | Un arreglo hecho para otro juego cortaba todos los triángulos después de la primera tarjeta. Quedaban 6 índices de 1.254 | `ssasr_oob_triangles = false` **[consola]** |

La escritura al bloquear la textura vino de Street12-NX, un port de *FIFA Street*, cuyo motor es de la misma familia. Aquí funcionó sin
cambios. Es la mejor prueba que tenemos de que estos fallos, y sus arreglos, son comunes a otros FIFA.

### En la PC, con la GPU emulada

| Qué ves | Por qué | Arreglo |
| --- | --- | --- |
| **Uniformes o gradas negros** | La misma lectura | `readback_resolve = "full"` con `readback_resolve_filter = "k_8_8_8_8:0x400000,k_8_8_8_8:0x40000"` **[PC]** |
| **El rival con tu uniforme** | La lectura "fast" da el cuadro anterior | Usar "full" con el filtro **[PC]** |
| **Velo beige** al devolverlo todo | Alguna otra imagen le da al juego una exposición equivocada | Devolver solo lo que nombra el filtro **[PC]** |
| **Velo beige** en todas las escenas 3D | Dos variables mezcladas en el traductor de shaders | Corregido aquí en el SDK **[PC]** |
| **Fondo negro** al elegir uniforme | Se perdía entre las distintas organizaciones de la memoria de la GPU | `render_target_path_vulkan = "fsi"` **[PC]** |
| **Faltan letras**, distintas cada vez | La textura de la fuente se subía mientras la CPU aún la escribía | Una textura escrita durante su propia carga queda como desactualizada y se vuelve a cargar. Corregido aquí en el SDK **[PC]** |

### Cómo encontrar los tuyos

En otro FIFA pueden cambiar el tamaño y el formato de esas imágenes. El método no:

1. **Devuélvelo todo una vez.** Si aparece lo que estaba negro, el fallo es de esta familia. No lo dejes así: es lento y puede
   estropear la exposición.
2. **Lista lo que se resuelve.** `readback_resolve_log` (PC) y las líneas "[wc14] resolve destination kind" (Switch) nombran cada
   tamaño y formato una vez.
3. **Parte la lista por la mitad** hasta que quede una sola entrada. Esa va en el filtro.
4. **Cuenta lo que se dibuja en los dos extremos.** Con las gradas vacías, `wc14_crowd_diag` contó 1.254 índices donde el juego los
   pedía y 6 donde se dibujaban. Una captura de un cuadro no había mostrado nada raro.
5. **Desconfía de los arreglos heredados.** Una base que sirve a muchos juegos trae arreglos que rompen otros.
   [off-by-default.md](off-by-default.md) los clasifica.

---

## 5. Medir bien

### Los cuadros por segundo no bastan

En la sesión 56 el registro decía 59,9 fps y quien jugaba decía "cámara lenta". Los dos tenían razón. El partido hacía unos **22 de sus
30 pasos por segundo** (calculado después con un conteo indirecto; aquella versión no tenía medidor).

Por eso la primera herramienta que hay que escribir es un **contador de pasos del partido**: un enganche en la función que hace uno, que
solo cuenta. [wc14_match_speed.cpp](../app/src/wc14_match_speed.cpp) escribe esto cada 10 s de juego:

```text
[wc14] match speed: 28.5 steps a second of 30 (95 %) in 10.0 s of play, slowest second 21.3; a step 32.2 ms, 26.7 of them on
a core, longest 56, 34 % over 33 ms; the half's clock 44:08
```

Cómo leerlo:

| Dato | Qué dice |
| --- | --- |
| Pasos por segundo ("steps a second") | la velocidad real del partido |
| El segundo más lento ("slowest second") | lo que nota quien juega |
| Lo que dura un paso ("a step") | el presupuesto es de 33,3 ms |
| ... en un núcleo ("on a core") | el trabajo; el resto es esperar un núcleo libre |
| El reloj del tiempo ("the half's clock") | permite encontrar el momento que te cuentan |

El reloj del partido es el mejor punto de encuentro con quien juega: "minuto 89, un pase raso por el área" se encontró enseguida en el
registro de arriba, aunque su reloj y el de la consola se llevaban seis minutos.

### Comparar dos versiones

- **El mismo filtro para las dos.** El nuestro: líneas de 10 s en las que el reloj del tiempo avanzó al menos 60 s y la imagen iba a más
  de 50 fps. Deja fuera cinemáticas, preparación de córners y menús.
- **El mismo modo y los mismos ajustes.** Dock y portátil son dos máquinas distintas (sección 8).
- **Mira los dibujos por cuadro.** Dicen qué tan pesado fue el partido. Dos partidos de una misma versión pueden diferir más de lo que
  aporta tu cambio.
- **Conoce tu margen de error.** Con 60 o 70 líneas, la media es fiable a unos ±0,07 pasos por segundo. Con 11 líneas, ±0,5: eso no
  dice nada.
- **Turnos dentro de una sesión, mejor que dos sesiones.** Enciende y apaga el cambio cada 10 a 60 segundos y suma cada mitad aparte. Así
  salieron los dos resultados más claros de la sección 6.
- **Si no se demuestra, dilo.** Varios de nuestros cambios no dieron nada que se pudiera medir. Están en la sección 10.

### Todas las sesiones, con un mismo filtro

Recalculado para esta guía desde los registros guardados, salvo las dos marcadas con *, que salen de las notas de entonces.

| Sesión | Modo | Líneas | Pasos por segundo | Paso (ms) | En un núcleo | Esperando | Pasos de más de 33 ms | Dibujos por cuadro |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 57 | portátil | 22 | 25,25 ± 0,28 | 38,8 | 27,6 | 11,3 | 86 % | 438 |
| 58 | portátil | 11 | 25,55 ± 0,50 | 38,3 | 28,6 | 9,7 | 81 % | 528 |
| 59 | portátil | 73 | 25,63 ± 0,14 | 38,4 | 29,1 | 9,3 | 83 % | 657 |
| 60 | portátil | 66 | 27,39 ± 0,17 | 35,3 | 27,5 | 7,8 | 61 % | 436 |
| 62 | portátil | 69 | 28,13 ± 0,12 | 33,9 | 26,9 | 7,0 | 52 % | 446 |
| 63 * | portátil | | 27,20 | 35,7 | 28,1 | 7,7 | | 512 |
| 64 * | portátil | | 29,17 | | 26,3 | | | 454 |
| 66 | portátil | 60 | 29,51 ± 0,07 | 30,0 | 25,6 | 4,4 | 24 % | 452 |
| 67 | portátil | 66 | 29,31 ± 0,08 | 30,9 | 25,6 | 5,3 | 30 % | 531 |
| 68 | portátil | 64 | 29,54 ± 0,07 | 29,6 | 25,1 | 4,5 | 22 % | 444 |
| 69 | dock | 65 | **29,96 ± 0,03** | 26,7 | 23,3 | 3,3 | 8 % | 444 |
| 70 | portátil | 17 | 28,91 ± 0,18 | 32,5 | 27,1 | 5,4 | 41 % | 627 |
| 70, memoria rápida | portátil | 25 | **29,84 ± 0,09** | 27,5 | 23,9 | 3,6 | 11 % | 632 |
| 72, instalación limpia | dock | 58 | 29,74 ± 0,06 | 28,5 | 24,4 | 4,1 | 16 % | 448 |

---

## 6. Rendimiento

### 6.1 Qué mueve el partido

En 214 tramos de diez segundos de tres sesiones, la velocidad del partido iba con **el trabajo propio del hilo principal** (correlación
de -0,84, unos -0,66 pasos por segundo por cada milisegundo más). Apenas iba con la GPU, los fps o el número de dibujos.

Así que hay tres formas de ganar, en este orden:

1. dejar que el hilo principal corra cuando está listo (prioridades);
2. quitar otro trabajo de los tres núcleos del juego;
3. acortar el propio trabajo del hilo principal.

### 6.2 Lo que dio cada cambio

"Turnos" significa encendido y apagado dentro de una sesión: lo más fiable. "Dos sesiones" son dos partidos distintos.

| Cambio | Antes | Después | Cómo se comparó |
| --- | --- | --- | --- |
| Memoria a 1600 MHz en portátil en vez de 1331 (`wc14_handheld_ram_1600`) | 28,91 pasos/s | **29,84** | misma versión, misma tarde |
| Hilo del partido con la prioridad del de cuadros (`wc14_match_priority = 58`) | 23,7 pasos/s | **25,5** | turnos, 17 contra 19 |
| Parte del sonido en el núcleo 3 (`wc14_core_balance`) | 28,80 pasos/s | **29,52** | turnos, 30 contra 26 líneas |
| Sin retraso del mando (`banjo_late_input = false`) | 25,0 pasos/s en las tomas de las gradas | **28,7** | dos sesiones |
| Interfaz en el núcleo 3, matrices a mano y paneles cerrados | 25,63 pasos/s | 27,39 | dos sesiones |
| Hilo de cuadros por encima de los trabajadores (`wc14_frame_priority = 58`) | 71 de 2.992 cuadros de más de 33 ms | **3 de 3.001** | turnos |
| Subir el hilo del limitador solo mientras espera (`wc14_wake_priority`) | tarde en el 40 % de los cuadros más lentos | 10 % | dos sesiones |
| Decodificador XMA: guardar cuadros repetidos y decodificación directa | 16,3 puntos del núcleo 3 | **6,5** | dos sesiones |
| Los bucles más usados del hilo de sonido, a mano | 47,4 puntos de un núcleo | 32,6 | sesiones 53 a 59 |
| Planes de movimiento de los jugadores, a mano | 82,2 puntos (los dos trabajadores) | 72,5 | dos sesiones |
| Poses de los esqueletos, a mano | 8,2 puntos | 4,4 | dos sesiones |
| Copias de niveles de textura para la CPU en memoria con caché | 14,4 ms por cuadro en el hilo de dibujo, tomas abiertas | 8,7 | dos sesiones |

### 6.3 Prioridades

En Horizon va primero el número más bajo, y un hilo que no es el primero puede esperar el turno de 10 ms de otro. Con tres núcleos
llenos, eso es un tercio de un paso. Este es el orden que funcionó, todo en `app/wc14_switch_defaults.toml`:

| Prioridad | Quién |
| --- | --- |
| 0x2A | la salida del sonido y los dos hilos mezcladores de XAudio (núcleo 3) |
| 0x2B, 0x2C | nuestra etapa de comandos (núcleo 3) y el hilo de dibujo (núcleo 1) |
| 0x2E | el decodificador XMA (núcleo 3) |
| 0x38 | el hilo del limitador, solo mientras espera |
| 0x39 | el hilo de sonido del juego |
| **0x3A** | **el hilo de cuadros y el del partido** |
| 0x3B | los trabajadores y todo lo demás |

**El orden del trabajo importa.** Subir el hilo principal se probó pronto, en la sesión 32, y fue peor: 53 fps y 403 bloques de sonido
tardíos. La misma idea dio +1,8 pasos por segundo en la sesión 57, con el sonido ya arreglado. Que una idea falle una vez no siempre
significa que sea mala.

### 6.4 El núcleo 3, con cuidado

El núcleo 3 es del sistema. Con el juego en marcha, de 50 a 55 puntos no eran nuestros. Lo que es seguro **[consola]**:

- Lleva allí solo lo pequeño y lo que pueda esperar: los mezcladores de XAudio, el decodificador, la interfaz.
- Para algo mayor, **decide mientras se juega, no de antemano**. La parte del sonido crece mientras al núcleo le sobra más de un 6 % y
  vuelve enseguida cuando no. Otras consolas llevan otros módulos del sistema; un reparto fijo hecho para la tuya puede ser malo en
  la de los demás.
- Lee después lo que pasó de verdad. La primera vez, la interfaz solo *prefería* el núcleo 3 y casi siempre se quedó en los otros.

### 6.5 Nativas: versiones a mano de las funciones más usadas

- Elige con el perfil *de un partido en la consola*. En la PC las cargas son otras.
- **Tienen que dar los mismos bits.** Aquí cada nativa se compara con la función generada, con llamadas reales grabadas de un partido y
  con otras inventadas. Todo lo raro se deja a la original antes de escribir nada.
- Haz que cada una cuente sus llamadas y cuántas dejó a la original. Nuestra nativa del compresor estaba bien y **nunca se usó**:
  habíamos entendido un argumento al revés. La prueba hacía sus propias llamadas y no podía verlo. El conteo del registro, sí.
- Mira también dentro de las copias incrustadas. 106 copias de otras funciones seguían llevando la versión lenta de una que ya tenía
  nativa.
- El código del juego calcula 1/x con dos vueltas del método de Newton. En la Switch la segunda no cambia ninguno de los 2^32 valores,
  así que sobra (`tools/newton_once.py`, 1.740 sitios). En las raíces cuadradas, no.

Espera menos de lo que te gustaría. Un partido es plano: las 10 primeras funciones son el 16 % de un paso largo, y hacen falta 200 para
llegar al 61 % **[PC]**.

### 6.6 Las gradas en cámara lenta: un retraso del mando

Los primeros planos de las gradas iban de 8 a 12 pasos por segundo, con el hilo del partido casi parado. La causa era nuestra: una
función que lee el mando lo más tarde posible para reducir la latencia. En este juego **el hilo que lee el mando es el que pide los
pasos del partido**, así que retrasarlo retrasa el partido. **[consola]** **[probable]** en cualquier FIFA cuyo hilo del mando lleve el
reloj del partido.

### 6.7 PGO

- Entrena con un partido entero, los dos tiempos, menús y minijuegos, en la consola.
- Entrena al final. Cualquier llamada nueva en una función le hace perder su perfil.
- Tras cambiar un perfil, limpia la carpeta de compilación: Ninja no vigila esos archivos.
- Un perfil **nuevo** sobre otro bueno anterior no dio nada por sí solo (-0,15 pasos por segundo, dentro del margen de error). Lo que
  cuenta es tener uno.

### 6.8 Lo que queda

Los momentos con muchos jugadores cerca de una portería aún se pasan del presupuesto: el peor segundo de nuestros dos partidos en
dock tuvo 25 pasos (69) y 21 (72). Los pasos largos se alargan por todas partes a la vez; el 40 % de lo que añaden son las decisiones de los jugadores
**[PC]**. No hay una sola función culpable.

---

## 7. Sonido

### Las piezas

El juego mezcla su sonido con el motor propio de EA (EAAudioCore), en bloques de 256 muestras, y se lo da a XAudio, que tiene **dos**
hilos mezcladores: uno dirige y el otro ayuda.

| Sonidos | Formato | Lo decodifica |
| --- | --- | --- |
| Público, cánticos, himnos, música, menús | EA-XMA | el decodificador XMA emulado |
| Narradores, megafonía, gritos de los jugadores | EASpeex, 32 kHz mono | el propio código del juego |

### Cortes todo el tiempo durante un partido

La sesión 51 tenía unos 120 bloques tardíos cada 10 segundos de juego. El mezclador que dirige tenía prioridad alta; su ayudante se
había quedado con la más baja, aunque solo necesita medio punto de un núcleo. El primero esperaba a un ayudante al que nunca le tocaba.

Dar al ayudante la prioridad y el núcleo del primero los llevó a **0**, sin compilar nada **[consola]**. Si tu sonido se corta solo
cuando el partido está cargado, mira antes que nada el segundo hilo.

### Seis canales o dos

El juego siempre mezcla seis canales. La Switch reproduce dos, así que al final se juntan. Mezclar en dos desde el principio
(`wc14_audio_stereo`) cuesta menos, y quien jugaba quedó contento con el sonido en las sesiones hechas así (de la 61 a la 71):

| En dock | Dos canales (69) | Seis canales (72) |
| --- | --- | --- |
| El trabajo de un bloque | 1,20 ms | 1,42 ms |
| Carga del sonido en los núcleos del partido | 12,7 puntos | 17,1, y hasta 21,3 al final del partido |
| Partido | 29,96 pasos/s | 29,74 |

Eran partidos distintos, así que no toda la diferencia es del sonido. No es la misma mezcla bit por bit: los compresores y las
reverberaciones oyen dos canales.

### Cuadros repetidos

Los sonidos del público se repiten una y otra vez. Guardar los cuadros ya decodificados resolvió el 77 % en un partido, con 0 diferencias
en 568.320 comparados **[PC]**, y el decodificador pasó de 16,3 a 6,5 puntos **[consola]**. Usa hasta 256 MB; con la mitad, en la PC
seguía resolviendo el 75 %.

### Sin resolver

En algunas sesiones quedan silencios muy cortos: 37 en la 67, 27 en la 68, 7 en la 72, pero 4 en la 66 y 1 en la 69. Culpamos a
nuestras prioridades y nos equivocamos: arreglarlas eliminó las vueltas perdidas del mezclador, no los silencios. Quien jugaba los oyó
en la sesión 67 y no en otras que tenían casi los mismos.

---

## 8. GPU, dock y portátil

| | Dock | Portátil | Portátil, memoria rápida |
| --- | --- | --- | --- |
| CPU | 1020 MHz | 1020 MHz | 1020 MHz |
| GPU | 768 MHz | 460,8 MHz | 460,8 MHz |
| Memoria | 1600 MHz | 1331 MHz | 1600 MHz |
| Tiempo de GPU por cuadro, jugando | 9,6 ms | de 11,8 a 14,3 ms | 13,1 ms (14,3 sin ella, la misma tarde) |

- **La GPU no es el límite durante el juego**: hay 16,7 ms. Bajar la resolución no aceleraría el partido.
- **Lo que cambia la velocidad de la CPU es la memoria.** Con el mismo reloj de CPU, el trabajo del hilo principal en cada paso bajó de
  27,1 a 23,9 ms con la memoria rápida. Es uno de los modos de la propia consola, no overclock. Gasta más batería; no medimos cuánto.
- **Donde la GPU sí es el límite:** los primeros planos de las gradas y la salida al campo, de 33 a 47 ms por cuadro en portátil.
  Dieciséis de las lecturas de textura de esos shaders eran la sombra suave, una por una. Leerlas en cuatro grupos da los mismos
  téxeles, y las escenas antes del partido bajaron de 38,4 a 33,0 ms por cuadro (dos sesiones, junto con otros cambios).
- **60 y 30.** El juego pide 30 en sus cinemáticas y tomas abiertas. Sigue *su* petición, no tu propia carga: un límite que bajaba a 30
  por sí solo se quedaba ahí al volver la cámara. Lo hace `frame_cap = "Auto"`.
- **Pasar de dock a portátil en pleno partido** funciona, con una pausa de hasta medio segundo en la única sesión que lo probó.
- **Shaders ya preparados.** Entrégalos con el port: sin ellos, el primer partido se detiene a compilar. Una sesión con instalación
  limpia aún encontró 9 nuevos entre 1.234, y un partido posterior 3 más. Recupera los archivos de la propia consola antes de publicar.

---

## 9. Cuelgues y cierres

| Qué pasó | Cómo se ve | Causa | Arreglo |
| --- | --- | --- | --- |
| Colgado en un minijuego | La música sigue, no hay imagen y nadie calcula | El único trabajador del grupo toma una tarea que espera a otra que solo él puede hacer (la compresión de la repetición). El juego tiene ese hueco; en la Xbox 360 se supone que siempre llega a tiempo | Quien espera ahí hace él mismo esa tarea: `wc14_replay_wait_help`. Actuó dos veces en la sesión siguiente **[consola]** |
| Cierre a los 26 minutos | Una lista de bloques libres con un puntero extraño | La Xbox 360 rechaza una escritura tras *cualquier* escritura en esa palabra; una comparación e intercambio normal solo mira el valor (el problema ABA) | Leer otra vez el siguiente elemento dentro del par exclusivo: `tools/list_pop.py` **[consola]** |
| Tareas que se podían perder | Se vería como el primero | La biblioteca de tareas cuenta con el orden de escritura de los núcleos de la Xbox 360. ARM no lo mantiene; una PC sí, así que la PC nunca lo muestra | Orden añadido a esa biblioteca: `tools/guest_order.py`. El hueco es real, pero no tenemos pruebas de que llegara a actuar |
| Cierre al arrancar, en una PC cargada | Una llamada a la dirección 0 a los 8 s | El juego deja de esperar una tarea a los 8 segundos y sigue sin ella | Esperar hasta que termine **[PC]** |
| Se cierra al elegir lado, solo en dock | `Function not implemented` | `std::thread::detach()` lanza un error en la Switch | Sin hilos separados **[consola]** |

**Antes de la primera sesión larga, enciende un vigilante.** `banjo_stall_watch_seconds = 8` escribe dónde está cada hilo cuando deja de
haber cuadros. Nuestro primer cuelgue ocurrió con él apagado, y durante un día lo explicamos mal. El segundo se resolvió en una noche.

### El partido que se congela por la microSD

A un jugador se le congelaba el partido de 2 a 8 segundos, más o menos una vez por tiempo; a nosotros nunca, porque nuestra tarjeta es más
rápida y tiene espacio. Los jugadores tienen tarjetas de todo tipo, así que este fallo te llegará por un reporte y no por tus pruebas.

**Por qué.** El juego graba cada cuadro del partido para sus repeticiones en `cache:\replay0.bin`. No espera a cada escritura, pero solo
mantiene **8** en marcha (`sub_82F9FC30`): con el disco duro de la Xbox 360 sobraba. El SDK completa cada escritura en el mismo hilo que la
pide, así que una tarjeta que deja de responder unos 0,3 s llena esas 8, y el partido espera a la tarjeta **[consola]**.

**Cómo reconocerlo.** En las pilas del vigilante, el hilo de archivos del juego está dentro de `NtWriteFile` y el hilo principal espera una
tarea que lo espera a él. Con `wc14_cache_drive = false` desaparece: el juego tiene su propio modo para una consola sin disco duro. No hemos
comparado sus repeticiones, así que lo usamos para diagnosticar y no como arreglo. Registra también las *escrituras* lentas: nosotros solo
registrábamos las lecturas, así que no se veía nada.

**El arreglo.** Los archivos de `cache:` se escriben en memoria, y un hilo los lleva a la tarjeta en bloques de 256 KB
([write_behind.cpp](../sdk/src/filesystem/write_behind.cpp), `cache_write_behind_mb`):

- Basta con memoria para 32 MB: unos 70 segundos de tarjeta parada. Un partido entero son 394 MB, demasiado para tenerlo en memoria.
- Una lectura debe ver lo que aún no está en la tarjeta, en el orden en que se escribió.
- Si la tarjeta rechaza un bloque (está llena), vuelve a la escritura directa, para que el propio juego vea el error.
- Solo para datos que se pueden perder al apagar. **Nunca para las partidas guardadas.**

**Pruébalo sin una tarjeta mala.** `cache_write_test_stall_ms = 3000` hace que cualquier tarjeta se pare 3 segundos cada 20. Con la nuestra, en
un partido entero: 45 paradas, el juego esperó 0 veces, 29,95 pasos/s **[consola]**. Una tarjeta que se para mientras el juego *lee* sus
propios archivos todavía puede causar un tirón.

---

## 10. Lo que no funcionó

Para que nadie tenga que probarlo de nuevo sin un motivo nuevo.

| Idea | Resultado |
| --- | --- |
| Subir la CPU a 1785 MHz (overclock) | Quedaban unos 100 bloques de sonido tardíos cada 10 s: no faltaba velocidad, fallaba el orden de los hilos |
| Limitar el partido a 30 fps | El sonido mejoró (de 190 a 290 bloques tardíos bajó a entre 3 y 21), pero el juego es de 60 fps y quien jugaba no lo quería |
| Un perfil de PGO nuevo, por sí solo | -0,15 pasos/s, dentro del margen de error |
| Predecir lecturas de memoria | -1,9 % del tiempo *en un modelo*; sin medir en la consola. Las esperas de este juego están demasiado repartidas |
| Recordar un paso tardío para recuperarlo | Menos de 128 avisos tardíos en un partido entero: casi nada que recuperar |
| Despertar al hilo que espera en cuanto acaba su tarea | de +0,06 a +0,13 pasos/s según el modelo |
| Copiar juntas las funciones más usadas | de 0 a 6 % de los ciclos de cada función |
| Dejar descansar nuestra etapa de comandos | Ahorró 1,9 puntos en el núcleo 3 y el hilo de dibujo pasó de 3,69 a 4,61 ms por cuadro |
| Atar el hilo del partido a un núcleo | No mejora a subirle la prioridad, según el modelo; mucho peor si otros pueden usar ese núcleo |
| Opus en vez de XMA | Ahorra espacio, no CPU |
| Un paso de tiempo variable | 110 funciones usan la constante 1/60 y 314 usan 60: no hay un único lugar que cambiar |

**Los modelos fueron útiles y siempre optimistas.** El nuestro, de los núcleos y sus colas, eligió bien *entre* ideas, pero prometía
cerca de un paso por segundo más de lo que dio la consola.

---

## 11. Llevarlo a otro FIFA

### Qué se puede reutilizar

| Pieza | ¿Sirve tal cual? | Qué hacer |
| --- | --- | --- |
| La base, el dibujo, la compilación | sí | seguir su guía |
| El orden de las prioridades (6.3) | **[probable]** | encontrar tus hilos; los nombres son direcciones |
| Devolver a la CPU uniformes, público y luz (4) | **[probable]** | comprobar tamaños y formatos |
| El contador de pasos, el limitador, la espera de la repetición | la idea | encontrar las funciones |
| Nativas de sonido y de partido | solo si la función es la misma | comparar el código; repetir sus pruebas con tu juego |
| Posiciones de Direct3D | solo con el mismo XDK | comprobarlas todas |
| Perfil de PGO, shaders preparados | no | hacer los tuyos |
| Direcciones de los enganches | **no** | ver abajo |

Los FIFA de años cercanos comparten el motor y lo cambian cada año. Cuanto más cercano el año (*FIFA 14* salió para esta consola unos
meses antes que este juego), más debería coincidir **[probable]**. Los más antiguos pueden tener otras bibliotecas, otro XDK y otro
código de tareas.

### Encontrar las mismas funciones

1. **Direct3D y las bibliotecas del sistema:** por firma, con `tools/xdk_sigmatch.py`. Con el mismo XDK suelen ser el mismo código en
   otro lugar.
2. **Entre dos versiones de un juego:** `tools/remap_by_image.py` (compara el código) y `tools/remap_by_refs.py` (compara quién apunta a
   él). Usa las dos y quédate con aquello en lo que coinciden: aquí coincidieron en más de 1.100 direcciones. Con funciones gemelas, una
   sola puede equivocarse.
3. **Entre dos FIFA distintos** (no lo hemos probado), por lo que *hace* cada función:

| Función | Cómo reconocerla |
| --- | --- |
| Un paso del partido (`sub_8236F1C0`) | Corre 30 veces por segundo jugando y nunca en los menús. El paso se pide con el nombre `Gameplay::Update` |
| El limitador de cuadros (`sub_82359A38`) | Un bucle que lee el contador de tiempo y nada más |
| El hilo de cuadros | El que llama a Swap; no te fíes de su nombre |
| Los dos mezcladores de XAudio (`sub_8396BE50`, `sub_8396BEB0`) | Dos hilos creados uno tras otro; uno despierta al otro y lo espera |
| Un bloque del sonido del juego (`sub_83930700`) | Se llama 187,5 veces por segundo en su propio hilo |
| La espera de la biblioteca de tareas (`sub_823FE2A0`) | Donde coinciden los trabajadores y el hilo principal en las pilas del perfilador |
| La espera de la repetición (`sub_825A0210`) | Espera una tarea llamada `ReplayDeltaCompress` |
| Las escrituras de la repetición (`sub_82F9FC30`) | Una rueda de 8 escrituras en marcha hacia el archivo de `cache:` |

### El primer día con otro FIFA

- [ ] Identificador del título, del disco y versión de cada edición que puedas revisar.
- [ ] ¿Tiene actualización? Empieza por ella.
- [ ] Versión del XDK, y si se conoce la organización de su dispositivo.
- [ ] Módulos aparte (`.xex.dll`).
- [ ] Dónde están los shaders y cuántos son.
- [ ] ¿Usa `cache:`? ¿Qué tamaño de archivo crea, y escribe ahí durante el partido (sección 9)?
- [ ] Sus archivos de ajustes: `AI_RUN_AT_30HZ`, su MSAA, su intervalo de presentación.
- [ ] Formatos de vídeo y sonido.
- [ ] ¿Hay otro port del mismo motor que leer antes?

Si se conoce el XDK y el motor es cercano, el camino al primer partido debería ser corto. Si no, prevé primero la organización de
Direct3D.

---

## 12. Mandos, partidas, idiomas y contenido bloqueado

**Mandos [consola]**

- Se reconocieron cuatro mandos a la vez, dos jugadores por lado: Joy-Con sueltos de lado y Pro Controller. No se jugó un partido
  entero con cuatro personas.
- Al empezar con un mando que no fuera el primero, el juego pedía un "perfil de jugador". `xam_all_users_signed_in = true` hace que
  todos los mandos sean parte del mismo perfil.
- Decide pronto si los botones van **por letra o por posición**, y que los botones en pantalla digan lo mismo. Aquí van por letra, y los
  dibujos de botones del juego se cambian en marcha (`wc14_switch_buttons`), a partir de la copia del juego de cada persona.
  Leer por letra va bien en los menús pero no en el partido: se espera el pase abajo y el tiro a la derecha, así que solo se intercambia
  la disposición Classic (`wc14_classic_switch`), y los dibujos la siguen porque el juego los pide por acción.
- Saltar la entrada al campo solo funciona cuando la escena está lista: una pulsación demasiado pronto se pierde. El juego es así.

**Partidas y descargas**

- Un paquete de Xbox 360 tiene un tipo. **El tipo 1 son datos guardados y el tipo 2, un complemento de verdad.** Las últimas plantillas
  de este juego son del tipo 1: van con las partidas, desempaquetadas, y el juego las abre solo. En la carpeta de los complementos no
  hacen nada **[consola]**.
- Un torneo ya empezado puede conservar sus plantillas viejas. Comprueba las nuevas en un partido rápido.

**Idiomas**

- Cada disco trae los suyos. El europeo en francés, español y neerlandés no lleva el archivo de la narración en inglés.
- El idioma de la narración se guarda en la partida. Al cambiar de disco pueden quedar textos en español con narración en inglés; se
  cambia en los ajustes de sonido del juego.

**Contenido bloqueado**

- Parte del juego dependía de un servidor o de una fecha: fases del partido, uniformes clásicos, balones, campañas. Busca las pocas
  funciones que *responden si algo está abierto*, en vez de cambiar la partida guardada.
- Pon un interruptor para cada tipo, apagado de fábrica. No todo el mundo quiere abrir lo mismo.
- Lo que se descargaba cada día no está en el disco y no puede volver.

---

## 13. Publicarlo

**Una instalación limpia es otra prueba.** Nuestra propia tarjeta tenía semanas de ajustes que nadie más tendría:

- 35 ajustes decididos durante las pruebas estaban solo en nuestro archivo. Quien empezara de cero no habría tenido las funciones a mano
  y habría tenido mal las prioridades. Ahora van dentro del NRO.
- Aun así se escapó uno. La primera instalación limpia tenía apagada la mezcla en estéreo, y todas las sesiones de la 61 a la 71 la
  tenían encendida. Se notó en 29,74 pasos por segundo, donde la 69 había dado 29,96.

Así que: bórralo todo, instala como lo haría cualquiera, juega un partido entero y **compara el archivo de ajustes** además de la
velocidad.

| Qué | Lo que hicimos |
| --- | --- |
| Archivos del juego | Ninguno en el repositorio ni en la descarga. Una página de instalación arma la carpeta en el navegador a partir de la imagen del disco y la actualización de cada persona |
| Varios discos | Un solo NRO; la página comprueba qué disco es y pide *su* actualización |
| Cómo abrirlo | Desde el menú HOME, con un acceso directo (forwarder), por la memoria y los cuatro núcleos |
| Registro | `warn` de fábrica: 98 KB en 29 minutos, contra 3,7 MB en 22 con `info`. Una fila del menú enciende el completo para avisar de un fallo |
| Valores del menú | Cada fila del menú debe tener el mismo valor de fábrica que los ajustes incluidos; si no, apagarla no se guarda |
| Shaders | Ya preparados, recuperados de una consola tras su última prueba |

**Aviso legal.** Comparte tu código, nunca el del juego: ni ejecutables, ni archivos, ni claves, ni código descompilado, ni imágenes
suyas. Pide una copia que sea de quien juega.

---

## 14. Anexos

### A. Los ajustes que se nombran aquí

| Ajuste | Valor aquí | Sección |
| --- | --- | --- |
| `wc14_match_priority`, `wc14_frame_priority` | 58 | 6.3 |
| `wc14_wake_priority` | 56 | 6.3 |
| `wc14_core_balance`, `wc14_front_end_core3` | true | 6.4 |
| `banjo_late_input` | false | 6.6 |
| `wc14_audio_stereo` | true | 7 |
| `banjo_xma_frame_cache`, `audio_xma_direct_decode` | true | 7 |
| `wc14_handheld_ram_1600` | true | 8 |
| `frame_cap` | "Auto" | 8 |
| `ssasr_oob_triangles` | false | 4 |
| `wc14_resolve_writeback`, `wc14_resolve_readback_sizes` | encendido, `1024x1024,256x256` | 4 |
| `banjo_stall_watch_seconds` | 8 | 9 |
| `wc14_cache_drive`, `cache_write_behind_mb` | true, 32 | 9 |
| `cache_write_test_stall_ms` | 0 (solo para pruebas) | 9 |
| `xam_all_users_signed_in` | true | 12 |

### B. Herramientas que conviene conocer

| Herramienta | Para |
| --- | --- |
| `tools/post_codegen.py` | todos los pasos después de generar el código |
| `tools/dll_pointer_scan.py`, `tools/pointer_fixpoint.py`, `tools/gap_sweep.py` | funciones que el generador no vio |
| `tools/switch_check.py`, `tools/override_labels_check.py` | comprobar tablas de saltos y funciones declaradas |
| `tools/xdk_sigmatch.py`, `tools/remap_by_image.py`, `tools/remap_by_refs.py` | volver a encontrar funciones |
| `tools/renut_shader_dump.py`, `tools/switch_shaders.ps1` | shaders |
| `tools/wc14_datax.py` | leer `datax.big` |
| `tools/hooks_bypassed.py`, `tools/direct_calls_late.py` | llamadas que se saltan un enganche o una copia |
| `tools/match_natives.py`, `tools/audio_natives.py` | poner las nativas en su lugar |
| `tools/pgo_profile_check.py`, `tools/pgo_port.py` | conservar un perfil |
| `tools/write_behind_test.sh` | probar las escrituras a `cache:` contra una tarjeta que se para |

### C. Palabras

| Palabra | Significado |
| --- | --- |
| Paso | un cálculo del partido, 30 por segundo |
| Punto | el 1 % de un núcleo |
| Nativa | una función del juego escrita de nuevo a mano, con el mismo resultado |
| Resolve | copiar una imagen de la memoria propia de la GPU a la principal |
| Lectura o devolución (readback) | dar a la CPU una imagen que hizo la GPU |
| Enlazar de nuevo (relink) | el mismo programa con sus funciones en otras direcciones |
| PGO | compilar con los conteos de una sesión real |
| NRO | un programa homebrew de la Switch |
| Bloque tardío | un trozo de sonido que no estuvo listo a tiempo |

### D. Créditos

Este port se apoya en el trabajo de otras personas: `renut_nx_ultimate_base` de ChanseyIsTheBest, el SDK de ReXGlue y el equipo de Xenia,
el dibujo de reNut y los ports de los que aprendió. De los juegos de fútbol en particular,
[Street12-NX](https://github.com/JohnJames29/Street12-NX) (la escritura que devolvió la luz al césped) y
[PES18-NX](https://github.com/JohnJames29/PES18-NX) (el modo de memoria en portátil). La lista completa está en el
[README](../README.md#credits) y en [THIRD_PARTY_NOTICES.md](../THIRD_PARTY_NOTICES.md).

Si portas otro FIFA con esta guía, anota por favor qué fue igual y qué no. Es la parte que nosotros no pudimos medir.
