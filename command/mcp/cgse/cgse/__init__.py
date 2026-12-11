"""cgse — ChatGPT share-link exporter.

An MCP-fronted, single-instance local daemon that boots a public ChatGPT share
page in a headless browser, takes the UNDERLYING conversation payload (never the
virtualized DOM), reconciles it for completeness, and promotes a markdown baf
atomically.

Scope is deliberately narrow: public chatgpt.com share links only. No account
login, no persistent authenticated profile, no private conversations, no general
web scraping.
"""

__version__ = "1.0.0"
