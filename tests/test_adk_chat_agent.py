"""Tests for Google ADK / GenAI v2 Conversational Agent and Python Sandbox (Code-as-Action)."""

import unittest
import asyncio
from atel_sentinel.tools.python_sandbox import execute_sandboxed_python
from atel_sentinel.agents.adk_chat_agent import run_conversational_agent, _deterministic_chat_fallback


class TestPythonSandbox(unittest.TestCase):
    """Validates secure sandboxed script execution and domain helper injection."""

    def test_safe_math_and_unit_execution(self):
        script = """
res = convert_units(1284, 'MHz', 'GHz')
result = {
    'converted_val': res['converted_value'],
    'unit': res['target_unit']
}
"""
        out = execute_sandboxed_python(script)
        self.assertTrue(out["success"])
        self.assertIsNotNone(out["result"])
        self.assertEqual(out["result"]["converted_val"], 1.284)
        self.assertEqual(out["result"]["unit"], "GHz")

    def test_security_blocks_dangerous_imports(self):
        script = "import os; os.listdir('.')"
        out = execute_sandboxed_python(script)
        self.assertFalse(out["success"])
        self.assertIn("Security error", out["error"])


class TestConversationalAgent(unittest.TestCase):
    """Validates the multi-tool chat turn reasoning and generative UI widget payloads."""

    def test_cone_search_chat_turn(self):
        res = _deterministic_chat_fallback("Perform a sky cone search at RA 210.91, Dec 54.31")
        self.assertIn("tool_cone_search", res.executed_tools)
        self.assertEqual(res.widget.widget_type, "spatial_map")
        self.assertIn("Matches", res.widget.widget_metrics)

    def test_pulsar_alert_chat_turn(self):
        res = _deterministic_chat_fallback("Show me all high-energy pulsars with spin period detections")
        self.assertIn("tool_query_alerts", res.executed_tools)
        self.assertEqual(res.widget.widget_type, "timing_telemetry")
        self.assertIn("Pulsar Alerts", res.widget.widget_metrics)

    def test_simbad_alias_chat_turn(self):
        res = _deterministic_chat_fallback("Resolve SN 2023ixf and show all its catalog aliases")
        self.assertIn("tool_resolve_simbad", res.executed_tools)
        self.assertEqual(res.widget.widget_type, "comparison_matrix")
        self.assertIn("Canonical ID", res.widget.widget_metrics)

    def test_async_agent_wrapper(self):
        async def _run():
            return await run_conversational_agent("Find fast blue optical transients in LanceDB")
        res = asyncio.run(_run())
        self.assertIsNotNone(res.response_text)
        self.assertTrue(len(res.executed_tools) > 0)
        self.assertIsNotNone(res.widget)


if __name__ == "__main__":
    unittest.main()
