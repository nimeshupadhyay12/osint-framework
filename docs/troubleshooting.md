# Troubleshooting

Use this page for the first checks when OSINT Framework does not start, a collector returns nothing, or a report looks wrong. Keep the evidence-first approach: record what you ran, what you expected, and what the tool actually returned.

## The app does not start

- Confirm that you followed the setup steps in the README for your operating system.
- Check your Python version and that the project dependencies installed without errors.
- If you use Docker, confirm that Docker is running and that the required ports are free.
- Copy the full error message, but remove API keys, tokens, and private target data before sharing it.

## A collector returns no results

- Check whether the source needs an API key or other configuration in your environment file. Never paste the key into an issue.
- Confirm that the target format matches what the collector expects, for example a domain, username, or email address.
- Try a known public example from `examples/` to separate a configuration problem from a source problem.
- Note the collector name, the time of the run, and any rate-limit or network error shown.

## Results look duplicated or weakly correlated

- Check whether the same evidence arrived from more than one source.
- Review the confidence and provenance fields before treating two records as the same entity.
- If correlation still looks wrong, reduce the case to the smallest set of synthetic records that shows the problem and include the expected grouping.

## Reports are missing evidence or citations

- Confirm that the collection run finished and that the evidence store was writable.
- Check whether the report template expects fields that your collector does not provide.
- Include the report format, the collector used, and a redacted excerpt showing the missing section.

## Still stuck?

Search existing issues first. If you open a new one, include your operating system, Python or Docker version, the command or screen you used, the full error message, and the smallest redacted example that reproduces the problem. Read `ETHICS.md` and `LEGAL.md` before collecting data about real people.
