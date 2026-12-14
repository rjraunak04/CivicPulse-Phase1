.PHONY: install test check

# Install project dependencies
install:
	python -m pip install -r requirements.txt

# Run automated tests
test:
	python -m pytest -v

# Verify installed dependencies
check:
	python -m pip check