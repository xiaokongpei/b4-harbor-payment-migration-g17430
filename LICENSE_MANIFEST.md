# Provenance and usage rights

This is an independently authored reconstruction of a live settlement
migration workflow. All service code, reference changes, exercises, harnesses,
fixtures and documentation were created for this task by gpt-forge with AI
assistance. There is no copied production system. The public reference
[bank reconciliation reporting](https://docs.stripe.com/reports/payout-reconciliation)
informed the business theme only. No provider API is called. The accounting
rules, wire contract and dataset were designed here.

## Grant

For the project material supplied in this repository, to the extent the
contributor holds rights, the commissioning customer and its authorized
operators may retain, reproduce, process, modify, translate, combine,
redistribute and use that material and derivatives for commercial and
noncommercial AI model training, evaluation, benchmarking and related data
preparation, including use by service providers for those purposes. These
permissions apply to original code, instructions, generated fixtures,
evaluation assets and records. They are worldwide, perpetual, non-exclusive
and require no additional royalty. No promise of exclusive ownership of
machine-generated material is made. Upstream software retains its own terms.

## What is included

- The application, exercise, reference solution and grading code are original.
  Dates, events, currencies, refunds and fault injections are synthetic.
  There are no production statements, real user records, access credentials or
  third-party private files.
- Logs record executions of this repository on those fixtures. The model
  prompt contains the authored task and starter files only, plus formatting
  and integration instructions. The short model continuation is included as
  evaluation evidence, not imported by the solution. Its unedited form and
  the extracted Python block are both supplied.
- third_party_licenses.json enumerates every tracked path by origin, including
  this manifest, and lists the runtime and evaluation tools with their exact
  identifiers, source and license text links. No third-party package source,
  base-image layers, downloaded model weights or runtime binaries are bundled.
  The standard library and SQLite come from the pinned upstream image.
  The Python license is also available inside that image at
  /usr/local/lib/python3.12/LICENSE.txt and Debian licenses under
  /usr/share/doc. Rebuilding uses those upstream distributions directly.

No external file access, live payments, paid account or personal data is
needed for evaluation. Fetching the public base image is the only network
requirement for the default build. The inference runtime and weights are
optional for regenerating the trial. Its recorded answer can be graded
without either dependency.
