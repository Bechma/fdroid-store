#!/usr/bin/env python3
"""Generate a clean GitHub Pages landing page + QR code for Bechma F-Droid Store."""

from __future__ import annotations

import html
import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path

import qrcode
import qrcode.image.svg


def pick_localized(value, fallback: str = "") -> str:
    if isinstance(value, str):
        return value
    if isinstance(value, dict):
        for key in ("es-ES", "es", "en-US", "en"):
            if key in value and value[key]:
                return str(value[key])
        for v in value.values():
            if v:
                return str(v)
    return fallback


def pick_icon(pkg_meta: dict) -> str | None:
    icon = pkg_meta.get("icon")
    if isinstance(icon, dict):
        for key in ("es-ES", "es", "en-US", "en"):
            entry = icon.get(key)
            if isinstance(entry, dict) and entry.get("name"):
                return "repo" + str(entry["name"])
        for entry in icon.values():
            if isinstance(entry, dict) and entry.get("name"):
                return "repo" + str(entry["name"])
    return None


def main() -> int:
    public_dir = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("public")
    repo_url = os.environ["FDROID_REPO_URL"].rstrip("/")
    fingerprint = os.environ["FDROID_FINGERPRINT"].replace(":", "").strip().upper()

    https_link = f"{repo_url}?fingerprint={fingerprint}"
    deep_link = https_link.replace("https://", "fdroidrepos://", 1)

    # Generate crisp SVG QR code
    qr = qrcode.QRCode(
        version=None,
        error_correction=qrcode.constants.ERROR_CORRECT_M,
        box_size=8,
        border=2,
    )
    qr.add_data(https_link)
    qr.make(fit=True)
    qr_svg_path = public_dir / "qr.svg"
    img = qr.make_image(image_factory=qrcode.image.svg.SvgPathImage)
    img.save(str(qr_svg_path))

    # Parse index-v2.json if available
    index_v2_path = public_dir / "repo" / "index-v2.json"
    app_cards: list[str] = []

    if index_v2_path.exists():
        index_data = json.loads(index_v2_path.read_text(encoding="utf-8"))
        packages = index_data.get("packages", {})
        for pkg_id, pkg_info in sorted(packages.items()):
            meta = pkg_info.get("metadata", {})
            versions = pkg_info.get("versions", {})
            name = pick_localized(meta.get("name"), pkg_id)
            summary = pick_localized(meta.get("summary"), "")
            icon_rel = pick_icon(meta)

            sorted_versions = sorted(
                versions.values(),
                key=lambda v: int(v.get("manifest", {}).get("versionCode", 0)),
                reverse=True,
            )
            latest_html = "<span class='badge muted'>Sin APK aún</span>"
            apk_btn = ""
            if sorted_versions:
                latest = sorted_versions[0]
                manifest = latest.get("manifest", {})
                ver_name = manifest.get("versionName", "?")
                ver_code = manifest.get("versionCode", "?")
                apk_name = latest.get("file", {}).get("name", "")
                is_dev = pkg_id.endswith(".dev")
                badge_cls = "badge dev" if is_dev else "badge prod"
                channel_label = "DEV" if is_dev else "PROD"
                latest_html = (
                    f"<span class='{badge_cls}'>{channel_label}</span> "
                    f"<span class='ver'>v{html.escape(str(ver_name))} (build {html.escape(str(ver_code))})</span>"
                )
                if apk_name:
                    href = "repo" + str(apk_name)
                    apk_btn = f"<a class='btn secondary' href='{html.escape(href)}'>Descargar APK directo</a>"

            icon_html = (
                f"<img class='app-icon' src='{html.escape(icon_rel)}' alt='{html.escape(name)}' />"
                if icon_rel
                else "<div class='app-icon placeholder'>APK</div>"
            )

            app_cards.append(
                f"""
                <article class="card app-card">
                  <div class="app-header">
                    {icon_html}
                    <div>
                      <h3>{html.escape(name)}</h3>
                      <div class="pkg">{html.escape(pkg_id)}</div>
                      <div class="meta-row">{latest_html}</div>
                    </div>
                  </div>
                  <p class="summary">{html.escape(summary)}</p>
                  <div class="actions">{apk_btn}</div>
                </article>
                """
            )

    if not app_cards:
        app_cards.append(
            "<div class='card'><p>Todavía no hay APKs publicados en este repositorio.</p></div>"
        )

    updated_at = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    spaced_fp = " ".join(fingerprint[i : i + 4] for i in range(0, len(fingerprint), 4))

    page_html = f"""<!doctype html>
<html lang="es">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>Bechma Store — Repositorio F-Droid</title>
  <style>
    :root {{
      --bg: #0b1220;
      --card: #131d31;
      --border: #223250;
      --text: #e6edf7;
      --muted: #93a4c3;
      --accent: #3b82f6;
      --prod: #15803d;
      --dev: #b45309;
    }}
    * {{ box-sizing: border-box; }}
    body {{
      margin: 0;
      font-family: system-ui, -apple-system, Segoe UI, Roboto, sans-serif;
      background: var(--bg);
      color: var(--text);
      line-height: 1.5;
    }}
    main {{
      max-width: 920px;
      margin: 0 auto;
      padding: 2rem 1.25rem 4rem;
    }}
    header {{ margin-bottom: 2rem; }}
    h1 {{ margin: 0 0 0.4rem; font-size: 2rem; }}
    .subtitle {{ color: var(--muted); margin: 0; }}
    .setup-grid {{
      display: grid;
      grid-template-columns: 1fr 220px;
      gap: 1.25rem;
      align-items: center;
      margin-bottom: 2rem;
    }}
    @media (max-width: 720px) {{
      .setup-grid {{ grid-template-columns: 1fr; }}
    }}
    .card {{
      background: var(--card);
      border: 1px solid var(--border);
      border-radius: 14px;
      padding: 1.25rem;
    }}
    .qr-box {{
      background: #ffffff;
      border-radius: 12px;
      padding: 0.75rem;
      display: flex;
      align-items: center;
      justify-content: center;
    }}
    .qr-box img {{ width: 100%; height: auto; display: block; }}
    .btn {{
      display: inline-block;
      background: var(--accent);
      color: #fff;
      text-decoration: none;
      padding: 0.65rem 1rem;
      border-radius: 10px;
      font-weight: 600;
      font-size: 0.95rem;
    }}
    .btn.secondary {{
      background: transparent;
      border: 1px solid var(--border);
      color: var(--text);
      padding: 0.45rem 0.8rem;
      font-size: 0.85rem;
    }}
    code {{
      display: block;
      background: #0a101d;
      border: 1px solid var(--border);
      border-radius: 8px;
      padding: 0.6rem 0.75rem;
      font-size: 0.85rem;
      overflow-x: auto;
      margin: 0.35rem 0 0.9rem;
      color: #bfdbfe;
      word-break: break-all;
    }}
    .label {{ font-size: 0.8rem; color: var(--muted); text-transform: uppercase; letter-spacing: 0.05em; }}
    .apps-grid {{
      display: grid;
      grid-template-columns: repeat(auto-fill, minmax(300px, 1fr));
      gap: 1rem;
    }}
    .app-header {{ display: flex; gap: 0.9rem; align-items: center; }}
    .app-icon {{
      width: 64px;
      height: 64px;
      border-radius: 14px;
      object-fit: cover;
      flex-shrink: 0;
      background: #0a101d;
    }}
    .app-icon.placeholder {{
      display: flex;
      align-items: center;
      justify-content: center;
      font-weight: 700;
      color: var(--muted);
    }}
    .app-card h3 {{ margin: 0; font-size: 1.1rem; }}
    .pkg {{ font-size: 0.8rem; color: var(--muted); font-family: monospace; }}
    .meta-row {{ margin-top: 0.35rem; }}
    .badge {{
      display: inline-block;
      padding: 0.12rem 0.45rem;
      border-radius: 6px;
      font-size: 0.72rem;
      font-weight: 700;
      color: #fff;
    }}
    .badge.prod {{ background: var(--prod); }}
    .badge.dev {{ background: var(--dev); }}
    .badge.muted {{ background: #334155; }}
    .ver {{ font-size: 0.85rem; color: var(--text); margin-left: 0.25rem; }}
    .summary {{ color: var(--muted); font-size: 0.92rem; margin: 0.85rem 0; }}
    footer {{ margin-top: 2.5rem; color: var(--muted); font-size: 0.82rem; text-align: center; }}
  </style>
</head>
<body>
  <main>
    <header>
      <h1>Bechma Store</h1>
      <p class="subtitle">Repositorio F-Droid personal con builds de producción y desarrollo.</p>
    </header>

    <section class="card setup-grid">
      <div>
        <p style="margin-top:0">
          Abre esta página desde tu Android con <strong>Droid-ify</strong> (o F-Droid / Neo Store) instalado y pulsa el botón, o escanea el código QR:
        </p>
        <p><a class="btn" href="{html.escape(deep_link)}">Añadir a Droid-ify / F-Droid</a></p>
        <div class="label">URL del repositorio</div>
        <code>{html.escape(repo_url)}</code>
        <div class="label">Huella SHA-256 (Fingerprint)</div>
        <code>{html.escape(spaced_fp)}</code>
      </div>
      <div class="qr-box">
        <img src="qr.svg" alt="QR repositorio F-Droid" />
      </div>
    </section>

    <h2>Apps disponibles</h2>
    <section class="apps-grid">
      {"".join(app_cards)}
    </section>

    <footer>
      Última actualización del índice: {html.escape(updated_at)}
    </footer>
  </main>
</body>
</html>
"""

    (public_dir / "index.html").write_text(page_html, encoding="utf-8")
    (public_dir / ".nojekyll").write_text("", encoding="utf-8")
    print(f"Generated landing page at {public_dir / 'index.html'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
