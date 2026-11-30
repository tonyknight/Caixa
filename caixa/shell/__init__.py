"""The box's shell (InterfaceUpdates, D1): the dashboard (`index.html`), the sidebar every page
shares, the section pages and their data, drawn by Caixa from the master database.

Every source declares a **section** (`sections.Section`): where it sits in the sidebar, its
dashboard card, its page and its data, the identities it links and what it does with Caixa
running. `builtin` registers the box's own; a new source registers one. `draw.draw_shell` draws
them all.
"""
