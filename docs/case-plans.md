# Case plans

A case plan lets you review a multi-identifier investigation before anything is queued. You describe the seeds, the purpose, and a finite request budget in a JSON file. The framework shows which no-key sources would run for each seed, and only queues work when you ask it to.

Planning makes no provider requests. Empty or unavailable results do not establish absence, and seeds in one plan are not assumed to belong to the same person. There is no automatic person expansion.

## Plan file format

Start from [`examples/case-plan.json`](../examples/case-plan.json):

```json
{
  "seeds": [
    {"query": "example.org", "type": "domain"},
    {"query": "+15550100100", "type": "phone", "region": "US"}
  ],
  "purpose": "Authorized defensive review of synthetic identifiers",
  "authorized": true,
  "max_requests": 40
}
```

Fields:

- `seeds`: 1 to 10 identifiers. Each seed has a `query` and an optional `type` of `auto`, `phone`, `email`, `username`, `domain`, `ip`, `url`, or `name`. The default type is `auto`. Phone seeds can carry a two-letter `region`. List each identifier once; duplicate normalised seeds are rejected.
- `purpose`: why the investigation is being run, 8 to 500 characters.
- `authorized`: must be `true`. Only plan investigations you are authorised to run.
- `max_requests`: the total HTTP request budget, from 1 to 200. The default is 100. The budget must allocate at least one request per seed.

Unknown fields are rejected, so keep the file to the fields above.

## Preview a plan

Preview validates the file and shows the review without saving or queueing anything:

```sh
osint-framework case-plan preview examples/case-plan.json
```

The preview lists each identifier, its status, and the sources selected for it, plus the total HTTP budget and how much of it is allocated to ready queries. A seed with no selected sources is marked as needing a local import; names and unsupported social URLs can fall into this group.

The budget is split across the seeds, with any remainder going to the earliest seeds. For example, 40 requests over 2 seeds allocates 20 to each.

## Save a plan to a case

Create the case first if it does not exist, then save the plan against it:

```sh
osint-framework case create "Example review"
osint-framework case-plan create CASE_ID examples/case-plan.json
```

Replace `CASE_ID` with the id printed when the case was created. Saving prints the plan review and a plan id. Nothing is queued yet, so you can still change your mind.

State is stored under `.osint-state` by default. Pass `--state PATH` to any `case-plan` command to use a different state directory, and use the same path for every step of the workflow.

## List saved plans

```sh
osint-framework case-plan list CASE_ID
```

This shows the plans saved for the case, including their ids and statuses.

## Queue a plan

Queueing is the step that submits work:

```sh
osint-framework case-plan queue CASE_ID PLAN_ID
```

Replace `PLAN_ID` with the id shown when the plan was saved or listed. Queueing submits the whole plan at once and prints the queued job ids. Review the preview before this step, because queueing is what spends the request budget.

## Workflow summary

1. Write the plan JSON with synthetic or authorised identifiers only.
2. Run `case-plan preview` and check the seeds, sources, and budget.
3. Create a case if needed, then `case-plan create` to save the plan.
4. Use `case-plan list` to confirm what is saved.
5. Run `case-plan queue` when you are ready to submit the work.
