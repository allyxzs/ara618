test:
	python3 -m unittest discover -s tests -v

demo:
	./bin/ara618 demo

serve:
	./bin/ara618 serve

grafico:
	./bin/ara618 grafico

assets:
	python3 tools/make_assets.py

check: test demo
	./bin/ara618 grafico /tmp/grafico-618.svg
	diff assets/grafico.svg /tmp/grafico-618.svg

clean:
	find . -name __pycache__ -type d -prune -exec rm -rf {} +
