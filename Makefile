PY ?= python

.PHONY: setup film validate radio smoke

setup:          ## create the virtualenv and install dependencies
	$(PY) -m venv .venv
	.venv/Scripts/python -m pip install -r requirements.txt || .venv/bin/python -m pip install -r requirements.txt

film:           ## run the whole pipeline (cached items are skipped)
	$(PY) -m pipeline.run

validate:       ## check storyboard.json against the schema and rules
	$(PY) -m pipeline.validate

radio:          ## narration-only prototype cut for user testing
	$(PY) -m pipeline.radio_cut

smoke:          ## call each provider once
	$(PY) -m pipeline.smoke_test
