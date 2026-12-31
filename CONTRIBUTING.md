# Contributing

Branch from the intended base. Run `python -m unittest discover -v` and
`python benchmark.py`. For the two optional source checks set ERPNEXT_ROOT
to a trusted unpacked ERPNext repository. Keep credentials and real customer
data out of fixtures. Add a regression test for every workflow change. Document
schema changes, failure handling, retry behavior and staging evidence in the PR.
