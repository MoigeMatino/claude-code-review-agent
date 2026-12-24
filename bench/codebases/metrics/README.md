# metrics

A nightly job that reads the web server's request log (CSV) and writes a latency and error
report. Results are cached between runs so a re-run on the same log is instant.

    python -m metrics.job access.csv
