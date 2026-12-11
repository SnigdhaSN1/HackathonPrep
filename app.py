from contextlib import redirect_stdout

import streamlit as st

import storage
from pipeline import run_pipeline
from samples import SAMPLES


class _StatusProgress:
    def __init__(self, status):
        self.status = status
        self.pending = ""

    def write(self, text):
        self.pending += text
        while "\n" in self.pending:
            line, self.pending = self.pending.split("\n", 1)
            if line.strip():
                self.status.write(line)
        return len(text)

    def flush(self):
        if self.pending.strip():
            self.status.write(self.pending)
        self.pending = ""


def _load_selected_example():
    selected_name = st.session_state.get("example_selector")
    sample = next(
        (sample for sample in SAMPLES if sample["name"] == selected_name),
        None,
    )
    if sample is not None:
        st.session_state["legacy_sql"] = sample["sql"]


def _show_migration_result(result):
    original, translated = st.columns(2)
    with original:
        st.subheader(f"Original ({result['dialect']})")
        st.code(result["source_sql"], language="sql")
    with translated:
        st.subheader("Azure SQL (T-SQL)")
        st.code(result["final_sql"], language="sql")

    if result["status"] == "success":
        st.success("Migration succeeded")
    else:
        st.error("Migration failed")

    attempts, optimized = st.columns(2)
    attempts.metric("Attempt count", result["attempt_count"])
    optimized.metric("Optimized", "Yes" if result["optimized"] else "No")

    with st.expander("Attempts"):
        if result["attempts"]:
            for attempt in result["attempts"]:
                st.markdown(f"**Attempt {attempt['attempt']} — {attempt['stage']}**")
                st.code(attempt["translated_sql"], language="sql")
                if attempt["error"]:
                    st.error(attempt["error"])
        else:
            st.write("No translation attempts were recorded.")

    with st.expander("Optimizer notes"):
        st.write(result["optimizer_notes"] or "No optimizer notes.")

    st.subheader("Sample rows")
    st.dataframe(result["sample_rows"], width="stretch")


def _show_history():
    runs = storage.list_runs()
    history_rows = [
        {
            "timestamp": run.get("timestamp"),
            "dialect": run.get("dialect"),
            "status": run.get("status"),
            "attempt_count": run.get("attempt_count"),
            "optimized": run.get("optimized"),
        }
        for run in runs
    ]
    st.dataframe(history_rows, width="stretch", hide_index=True)

    if not runs:
        st.info("No saved runs are available.")
        return

    options = [
        f"{index + 1}: {run.get('timestamp', 'Unknown time')} "
        f"| {run.get('dialect', 'Unknown dialect')} | {run.get('id', 'No ID')}"
        for index, run in enumerate(runs)
    ]
    selected_run_label = st.selectbox("View a run", options=options)
    selected_run = runs[options.index(selected_run_label)]
    original, translated = st.columns(2)
    with original:
        st.subheader(f"Original ({selected_run.get('dialect', 'Unknown')})")
        st.code(selected_run.get("source_sql", ""), language="sql")
    with translated:
        st.subheader("Azure SQL (T-SQL)")
        st.code(selected_run.get("final_sql", ""), language="sql")


def main():
    st.set_page_config(
        page_title="SQL Modernization: Multi-Agent Migration",
        layout="wide",
    )
    st.title("SQL Modernization: Multi-Agent Migration")

    if "legacy_sql" not in st.session_state:
        st.session_state["legacy_sql"] = ""
    if "last_result" not in st.session_state:
        st.session_state["last_result"] = None
    if "pipeline_error" not in st.session_state:
        st.session_state["pipeline_error"] = None

    with st.sidebar:
        st.header("Migration settings")
        dialect = st.selectbox("Source dialect", ("Oracle", "Teradata", "DB2"))
        st.selectbox(
            "Load example",
            ("Choose an example...", *(sample["name"] for sample in SAMPLES)),
            key="example_selector",
            on_change=_load_selected_example,
        )

        st.header("Run statistics")
        stats = storage.get_stats()
        st.metric("Total runs", stats["total_runs"])
        st.metric("Successes", stats["successes"])
        st.metric("Failures", stats["failures"])
        st.metric("Average attempts", f"{stats['average_attempt_count']:.2f}")

    migrate_tab, history_tab = st.tabs(("Migrate", "History"))

    with migrate_tab:
        st.text_area("Legacy SQL", height=300, key="legacy_sql")
        if st.button("Migrate", type="primary"):
            source_sql = st.session_state["legacy_sql"]
            if not source_sql.strip():
                st.warning("Enter SQL or load an example before migrating.")
            else:
                progress = None
                try:
                    with st.status("Running migration...", expanded=True) as status:
                        progress = _StatusProgress(status)
                        with redirect_stdout(progress):
                            result = run_pipeline(source_sql, dialect)
                        progress.flush()
                        st.session_state["last_result"] = result
                        st.session_state["pipeline_error"] = None
                        status.update(label="Migration complete", state="complete")
                except Exception as error:
                    if progress is not None:
                        progress.flush()
                    st.session_state["last_result"] = None
                    st.session_state["pipeline_error"] = str(error)
                    st.error(f"Migration failed: {error}")

        if st.session_state["pipeline_error"]:
            st.error(f"Migration failed: {st.session_state['pipeline_error']}")
        elif st.session_state["last_result"] is not None:
            _show_migration_result(st.session_state["last_result"])

    with history_tab:
        _show_history()


if __name__ == "__main__":
    main()
