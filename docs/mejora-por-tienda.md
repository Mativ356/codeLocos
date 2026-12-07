# Mejora del motor por tienda (FreshRetailNet-50K)

> Archivo generado por `python preparar_ejemplo.py` (spec 003). No se edita a mano.

Cada tienda se corrió **por separado** con el motor genérico, entregando solo lo que entregaría un negocio: fecha, local, producto, categoría y cantidad (sin columnas de stock, así que los quiebres no se corrigen). El modelo se elige con 4 semanas y el error se mide en las 4 siguientes, que la elección no vio: del 29-05-2024 al 25-06-2024.

WAPE = error absoluto total / venta total (menor es mejor). Mejora = 1 − WAPE del motor / WAPE de repetir la semana pasada. Todas las cifras son **medido**.

Mínima 8,8 % · mediana (posición 20 de 40) 20,1 % · máxima 24,7 %. La demo usa la tienda mediana, **768**, no la mejor.

| # | Tienda | Productos | WAPE motor | WAPE dueño | Mejora |
|---|---|---|---|---|---|
| 1 | 690 | 10 | 0,461 | 0,506 | 8,8 % |
| 2 | 895 | 45 | 0,373 | 0,424 | 12,1 % |
| 3 | 248 | 27 | 0,416 | 0,475 | 12,6 % |
| 4 | 82 | 24 | 0,397 | 0,459 | 13,4 % |
| 5 | 663 | 20 | 0,263 | 0,306 | 14,1 % |
| 6 | 483 | 58 | 0,410 | 0,484 | 15,3 % |
| 7 | 640 | 98 | 0,348 | 0,421 | 17,3 % |
| 8 | 356 | 26 | 0,286 | 0,348 | 17,9 % |
| 9 | 326 | 38 | 0,278 | 0,340 | 18,2 % |
| 10 | 439 | 96 | 0,350 | 0,429 | 18,3 % |
| 11 | 728 | 20 | 0,456 | 0,560 | 18,5 % |
| 12 | 81 | 95 | 0,351 | 0,432 | 18,8 % |
| 13 | 665 | 35 | 0,279 | 0,344 | 19,0 % |
| 14 | 687 | 40 | 0,270 | 0,334 | 19,1 % |
| 15 | 848 | 37 | 0,299 | 0,370 | 19,1 % |
| 16 | 567 | 97 | 0,339 | 0,421 | 19,5 % |
| 17 | 603 | 42 | 0,382 | 0,474 | 19,5 % |
| 18 | 736 | 72 | 0,333 | 0,416 | 19,8 % |
| 19 | 202 | 107 | 0,296 | 0,369 | 19,8 % |
| 20 | 768 (demo) | 33 | 0,491 | 0,614 | 20,1 % |
| 21 | 569 | 69 | 0,329 | 0,412 | 20,2 % |
| 22 | 626 | 24 | 0,403 | 0,506 | 20,3 % |
| 23 | 395 | 85 | 0,318 | 0,402 | 20,9 % |
| 24 | 112 | 75 | 0,323 | 0,409 | 21,1 % |
| 25 | 174 | 87 | 0,330 | 0,421 | 21,5 % |
| 26 | 457 | 87 | 0,397 | 0,508 | 21,8 % |
| 27 | 378 | 94 | 0,317 | 0,406 | 21,9 % |
| 28 | 494 | 97 | 0,348 | 0,446 | 22,0 % |
| 29 | 400 | 25 | 0,421 | 0,540 | 22,0 % |
| 30 | 449 | 99 | 0,352 | 0,451 | 22,0 % |
| 31 | 76 | 57 | 0,335 | 0,430 | 22,0 % |
| 32 | 741 | 88 | 0,327 | 0,421 | 22,3 % |
| 33 | 373 | 73 | 0,359 | 0,463 | 22,4 % |
| 34 | 393 | 34 | 0,424 | 0,547 | 22,4 % |
| 35 | 817 | 117 | 0,334 | 0,430 | 22,4 % |
| 36 | 160 | 100 | 0,321 | 0,416 | 22,8 % |
| 37 | 563 | 51 | 0,321 | 0,420 | 23,6 % |
| 38 | 57 | 82 | 0,307 | 0,402 | 23,8 % |
| 39 | 74 | 92 | 0,338 | 0,446 | 24,3 % |
| 40 | 792 | 25 | 0,501 | 0,665 | 24,7 % |

## Datos

- Wang, Y., Gu, J., Long, L., Li, X., Shen, L., Fu, Z., Zhou, X. y Jiang, X. (2025). FreshRetailNet-50K: A Stockout-Annotated Censored Demand Dataset for Latent Demand Recovery and Forecasting in Fresh Retail. arXiv:2505.16319. https://arxiv.org/abs/2505.16319
- Licencia y descarga: ver la sección «Datos» del README.
