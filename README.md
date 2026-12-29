# Bechma Store (Repositorio F-Droid)

Tienda F-Droid personal automatizada con **GitHub Actions** y publicada en **GitHub Pages**.

- **Web / QR para añadir al móvil:** https://bechma.github.io/fdroid-store/
- **URL del repositorio (Droid-ify / F-Droid):** `https://bechma.github.io/fdroid-store/repo`

## Cómo añadir un nuevo proyecto Android

1. Configura tu nuevo repo para subir sus APKs firmados a **GitHub Releases** (estable para `prod`, pre-release para `dev`).
2. Añade el repositorio a [`apps.json`](apps.json):
   ```json
   {
     "repo": "Bechma/nuevo-proyecto",
     "includePrereleases": true,
     "maxReleasesPerChannel": 2
   }
   ```
3. *(Opcional)* Añade ficha e icono en `metadata/<applicationId>.yml` y `metadata/<applicationId>/es-ES/icon.png`.
4. Haz push a `main` (o ejecuta manualmente el workflow **Update & Publish F-Droid Store**).

## Actualización instantánea tras compilar (opcional)

Este repositorio se sincroniza automáticamente cada hora y en cada push a `main`.
Si quieres que se actualice al segundo en cuanto termine el build de una app:

1. Crea un **Fine-grained Personal Access Token** con permiso `Contents: Read and write` **solo** sobre `Bechma/fdroid-store`.
2. Añádelo como secreto `FDROID_DISPATCH_TOKEN` en cada repositorio de tus apps.
