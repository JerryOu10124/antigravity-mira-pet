"""Optional browser regression test. Set MIRA_BROWSER_CHANNEL=chrome with Playwright installed."""

import os
import sys
import unittest
from pathlib import Path
from unittest.mock import patch


@unittest.skipUnless(os.environ.get("MIRA_BROWSER_CHANNEL"), "Requires a Playwright browser")
class SidebarTests(unittest.TestCase):
    def test_disconnect_and_reconnect_are_read_only(self):
        from playwright.sync_api import expect, sync_playwright

        scripts = Path(__file__).resolve().parents[1] / "plugin" / "scripts"
        with patch.object(sys, "path", [str(scripts), *sys.path]):
            import panel

        with sync_playwright() as pw, patch.object(panel, "language", return_value="en"):
            browser = pw.chromium.launch(channel=os.environ["MIRA_BROWSER_CHANNEL"])
            page = browser.new_page(viewport={"width": 320, "height": 800})
            errors = []
            page.on("pageerror", lambda exc: errors.append(str(exc)))
            # Only emulate the host. Load the same iframe as resources/read.
            page.set_content("""
                <style>body{margin:0}iframe{border:0;width:100%;height:100vh}</style>
                <iframe></iframe><script>
                window.calls = [];
                window.offline = false;
                onmessage = e => {
                  const {id, method, params} = e.data;
                  if (!id) return;
                  const reply = {id, jsonrpc: '2.0'};
                  if (method === 'tools/call') {
                    calls.push(params.arguments.action);
                    if (offline) reply.error = {code:-32603, message:'offline'};
                    else reply.result = {structuredContent: {
                      language:'en', running:true, visible:false, width:184, caption:'Hidden',
                      recent:['Model calls: 1', 'Started: 1', 'Finished: 1', '12:00:00  Reading']
                    }};
                  } else reply.result = {};
                  e.source.postMessage(reply, '*');
                };
                </script>
            """)
            frame = page.frames[1]
            frame.set_content(panel.page())
            expect(frame.locator("#live")).to_have_text("Hidden")
            expect(frame.locator("#recent")).to_contain_text("Reading")
            frame.select_option("#states", "coding")
            page.evaluate("offline=true")
            frame.click("#pause")
            expect(frame.locator("#show")).to_have_text("Reconnect")
            expect(frame.locator("#recent")).to_be_empty()
            expect(frame.locator("#summary")).to_be_empty()
            self.assertEqual(frame.locator("button:enabled,select:enabled").count(), 1)
            page.evaluate("offline=false")
            frame.click("#show")
            expect(frame.locator("#live")).to_have_text("Hidden")
            expect(frame.locator("#states")).to_have_value("coding")
            expect(frame.locator("#states option")).to_have_count(53)
            self.assertEqual(frame.evaluate("document.documentElement.scrollWidth"), 320)
            calls = page.evaluate("calls")
            self.assertIn("pause", calls)
            self.assertEqual(calls[-1], "status")
            self.assertFalse(set(calls) - {"status", "pause"})
            self.assertEqual(errors, [])
            browser.close()
