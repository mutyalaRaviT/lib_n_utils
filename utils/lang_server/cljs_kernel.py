"""
ClojureScript Jupyter kernel — thin proxy to the LineageQ API server's nbb nREPL.
Requires the API server running at localhost:5111 with clojurescript kernel available.
"""

import json
import urllib.request
import urllib.error
from ipykernel.kernelbase import Kernel

API_URL = "http://127.0.0.1:5111/execute?kernel=clojurescript"


class ClojureScriptKernel(Kernel):
    implementation = "clojurescript-nbb"
    implementation_version = "0.1"
    language = "clojurescript"
    language_version = "nbb"
    language_info = {
        "name": "clojurescript",
        "mimetype": "text/x-clojurescript",
        "file_extension": ".cljs",
    }
    banner = "ClojureScript (nbb) — via LineageQ API server"

    def do_execute(self, code, silent, store_history=True,
                   user_expressions=None, allow_stdin=False):
        code = code.strip()
        if not code:
            return {
                "status": "ok",
                "execution_count": self.execution_count,
                "payload": [],
                "user_expressions": {},
            }

        try:
            body = json.dumps({"code": code}).encode("utf-8")
            req = urllib.request.Request(
                API_URL, data=body,
                headers={"Content-Type": "application/json"},
            )
            with urllib.request.urlopen(req, timeout=60) as resp:
                result = json.loads(resp.read().decode("utf-8"))
        except urllib.error.URLError as e:
            self._send_error(f"Cannot reach API server at 127.0.0.1:5111\n"
                             f"Start it with: ./run_lang_server.sh\n\n{e}")
            return self._err_reply("ConnectionError")
        except Exception as e:
            self._send_error(str(e))
            return self._err_reply("ExecutionError")

        if not silent:
            for out in result.get("outputs", []):
                otype = out.get("type", "text")
                text = out.get("text", "")
                html = out.get("html", "")
                if otype == "html" or (text.lstrip().startswith("<") and ">" in text):
                    self.send_response(self.iopub_socket, "display_data", {
                        "data": {"text/html": html or text},
                        "metadata": {},
                    })
                elif otype == "error":
                    self._send_error(text)
                else:
                    self.send_response(self.iopub_socket, "stream", {
                        "name": "stdout",
                        "text": text + "\n",
                    })

        if result.get("status") == "error":
            return self._err_reply("EvalError")

        return {
            "status": "ok",
            "execution_count": self.execution_count,
            "payload": [],
            "user_expressions": {},
        }

    def _send_error(self, text):
        self.send_response(self.iopub_socket, "stream", {
            "name": "stderr",
            "text": text + "\n",
        })

    def _err_reply(self, ename):
        return {
            "status": "error",
            "execution_count": self.execution_count,
            "ename": ename,
            "evalue": "",
            "traceback": [],
        }


if __name__ == "__main__":
    from ipykernel.kernelapp import IPKernelApp
    IPKernelApp.launch_instance(kernel_class=ClojureScriptKernel)
