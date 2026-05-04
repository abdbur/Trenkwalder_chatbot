.PHONY: install chat index eval clean

install:
	python3 -m venv .venv
	. .venv/bin/activate && pip install -r requirements.txt

chat:
	. .venv/bin/activate && python -m src.cli

index:
	. .venv/bin/activate && python -m src.retrieval build

eval:
	. .venv/bin/activate && python -m evals.run

clean:
	rm -rf .chroma .pytest_cache
	find . -name "__pycache__" -type d -exec rm -rf {} +
