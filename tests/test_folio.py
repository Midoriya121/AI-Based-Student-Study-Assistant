"""Run with python -m unittest discover -s tests -v. No Ollama needed."""
from io import BytesIO
import json
import os
import unittest
from unittest.mock import patch

from pypdf import PdfWriter

import app
import documents
import model
import study

SAMPLE = (app.ROOT / "examples/binary-search.pdf").read_bytes()


def post(path, body, size=None):
    env = {"PATH_INFO": path, "REQUEST_METHOD": "POST", "HTTP_X_FOLIO": "1",
           "CONTENT_LENGTH": str(len(body) if size is None else size), "wsgi.input": BytesIO(body)}
    statuses = []
    data = app.application(env, lambda status, headers: statuses.append(status))
    return statuses[0], json.loads(data[0])


class DocumentTests(unittest.TestCase):
    def test_sample(self):
        status, data = post("/api/read", SAMPLE)
        self.assertEqual(status, "200 OK")
        self.assertEqual(data["pages"], 2)
        self.assertIn("[Page 1]", data["parts"][0])
        self.assertIn("[Page 2]", data["parts"][0])
        self.assertIn("O(log n)", data["parts"][0])

    def test_blank_and_encrypted(self):
        writer = PdfWriter()
        writer.add_blank_page(width=100, height=100)
        for message in ("selectable", "locked"):
            buf = BytesIO()
            if message == "locked":
                writer.encrypt("test")
            writer.write(buf)
            self.assertIn(message, post("/api/read", buf.getvalue())[1]["error"])

    def test_bad_file_and_size(self):
        self.assertIn("400", post("/api/read", b"not a PDF")[0])
        self.assertIn("400", post("/api/read", b"", app.MAX_UPLOAD + 1)[0])

    def test_preserve_long_text_and_page_numbers(self):
        parts = documents.sections(["", "abc " * 4000, "final paragraph"])
        self.assertTrue(all(len(part) <= documents.SECTION_SIZE for part in parts))
        self.assertEqual(sum(p.count("abc") for p in parts), 4000)
        self.assertTrue(parts[0].startswith("[Page 2]"))
        self.assertIn("[Page 3]\nfinal paragraph", parts[-1])

    def test_retrieve_from_end(self):
        parts = documents.sections(["ordinary text " * 700, "The median is 12."])
        text = documents.relevant_text(parts, "What is the median?")
        self.assertTrue(text.startswith("[Page 2]"))
        self.assertLessEqual(len(text), documents.SECTION_SIZE)


class StudyTests(unittest.TestCase):
    @patch.object(model.client, "open")
    def test_all_tools_through_api(self, send):
        sample = post("/api/read", SAMPLE)[1]["parts"]
        for task in study.TASKS:
            pairs = task in ("practice", "cards")
            result = [{"question": "Target?", "answer": "30 [Page 1]"}] if pairs else "30 [Page 1]"
            content = json.dumps(result) if pairs else result
            reply = {"message": {"content": content}}
            send.return_value.__enter__.return_value = BytesIO(json.dumps(reply).encode())
            request = {"task": task, "parts": sample, "question": "What is the target?"}
            status, data = post("/api/study", json.dumps(request).encode())
            self.assertEqual(status, "200 OK")
            self.assertEqual(data, {"result": result, "source": sample[0]})
            sent = send.call_args.args[0]
            self.assertTrue(sent.full_url.endswith("/api/chat"))
            payload = json.loads(sent.data)
            self.assertFalse(payload["stream"])
            self.assertEqual(payload.get("format"), study.PAIR_SCHEMA if pairs else None)
            self.assertIn(sample[0], payload["messages"][1]["content"])
            if task == "ask":
                self.assertIn("What is the target?", payload["messages"][1]["content"])

    @patch.object(model, "chat", return_value='[{"answer":"missing question"}]')
    def test_invalid_cards(self, chat):
        with self.assertRaisesRegex(RuntimeError, "usable questions"):
            study.generate("cards", ["a passage"])

    @patch.object(model, "chat")
    def test_reject_invalid_requests_before_inference(self, chat):
        for args in [("ask", ["text"], " "), ("unknown", ["text"]), ("notes", []),
                     ("notes", ["x" * 3001])]:
            with self.assertRaises(ValueError):
                study.generate(*args)
        chat.assert_not_called()

    @patch.object(model.client, "open", side_effect=ConnectionRefusedError())
    def test_model_offline(self, send):
        self.assertFalse(model.status()["ready"])
        with self.assertRaisesRegex(RuntimeError, "Cannot reach"):
            study.generate("notes", ["short passage"])

    @patch.dict(os.environ, {"ALLOW_REMOTE_OLLAMA": "0"})
    def test_remote_default_and_cloud_tag(self):
        with patch.object(model, "BASE_URL", "https://test.invalid"):
            with self.assertRaises(RuntimeError):
                model.check_config()
        with patch.object(model, "MODEL", "test:cloud"):
            with self.assertRaises(RuntimeError):
                model.check_config()


if __name__ == "__main__":
    unittest.main()
