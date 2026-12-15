"""D-RAG-001: shared engine config, independent instances."""

import unittest

from services.rag_engine.config import RagInstanceConfig, RagTables, literature_config, tool_docs_config
from services.search.pg_paragraph_retriever import PGParagraphRetriever


class RagEngineConfigTest(unittest.TestCase):
    def test_instances_have_independent_dsn_table_provider_and_route(self):
        literature = literature_config()
        tool_docs = tool_docs_config()
        self.assertNotEqual(literature.instance_id, tool_docs.instance_id)
        self.assertNotEqual(literature.dsn_env, tool_docs.dsn_env)
        self.assertNotEqual(literature.tables, tool_docs.tables)
        self.assertNotEqual(literature.provider, tool_docs.provider)
        self.assertNotEqual(literature.route, tool_docs.route)
        self.assertEqual(tool_docs.tables.schema, "tool_docs")

    def test_config_resolves_dsn_from_its_own_env(self):
        config = RagInstanceConfig(instance_id="tool_docs", dsn_env="SCIPAL_TOOL_DOCS_DSN")
        self.assertEqual(config.dsn({"SCIPAL_TOOL_DOCS_DSN": "tool-dsn"}), "tool-dsn")
        self.assertEqual(config.dsn({}), "")

    def test_invalid_sql_identifier_is_rejected(self):
        with self.assertRaises(ValueError):
            RagTables(papers="papers; select 1")

    def test_literature_retriever_can_use_tool_docs_tables(self):
        config = tool_docs_config()
        retriever = PGParagraphRetriever(dsn="", tables=config.tables)
        self.assertEqual(retriever.fts.tables, config.tables)


if __name__ == "__main__":
    unittest.main()
