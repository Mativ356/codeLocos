"""Django sirve el frontend armado en `/` (spec 006, D5)."""
import shutil
import tempfile
from pathlib import Path

from django.test import SimpleTestCase, override_settings


class FrontendTest(SimpleTestCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.dist = Path(tempfile.mkdtemp(prefix="justo-dist-"))
        (cls.dist / "assets").mkdir()
        (cls.dist / "index.html").write_text("<div id=root></div>", encoding="utf-8")
        (cls.dist / "assets" / "app.js").write_text("console.log(1)", encoding="utf-8")
        (cls.dist.parent / "secreto.txt").write_text("no", encoding="utf-8")

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.dist, ignore_errors=True)
        (cls.dist.parent / "secreto.txt").unlink(missing_ok=True)
        super().tearDownClass()

    def contenido(self, respuesta):
        return b"".join(respuesta.streaming_content)

    def test_indice_y_archivos(self):
        with override_settings(FRONTEND_DIST=self.dist):
            raiz = self.client.get("/")
            self.assertEqual(raiz.status_code, 200)
            self.assertIn(b"id=root", self.contenido(raiz))
            self.assertEqual(self.contenido(self.client.get("/assets/app.js")), b"console.log(1)")
            # Cualquier otra ruta es la app: decide la pantalla con /api/panel.
            self.assertIn(b"id=root", self.contenido(self.client.get("/produccion")))

    def test_no_sale_de_la_carpeta(self):
        with override_settings(FRONTEND_DIST=self.dist):
            respuesta = self.client.get("/../secreto.txt")
            self.assertNotIn(b"no", self.contenido(respuesta) if respuesta.streaming else respuesta.content)

    def test_la_api_sigue_siendo_404_en_json(self):
        with override_settings(FRONTEND_DIST=self.dist):
            respuesta = self.client.get("/api/no-existe")
        self.assertEqual(respuesta.status_code, 404)
        self.assertEqual(respuesta.json()["error"], "no_existe")

    def test_sin_build_dice_como_armarlo(self):
        with override_settings(FRONTEND_DIST=self.dist / "no-esta"):
            respuesta = self.client.get("/")
        self.assertEqual(respuesta.status_code, 503)
        self.assertIn("npm run build", respuesta.content.decode())

    def test_solo_get(self):
        with override_settings(FRONTEND_DIST=self.dist):
            self.assertEqual(self.client.post("/").status_code, 405)
