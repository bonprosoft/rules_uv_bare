# Run the same end-to-end tests locally and in CI. See tests/README.md.
EXAMPLES := basic native env_provider import_from_rules_python native_cross
CROSS_TARGETS := cross-linux_x86_64 cross-linux_aarch64 cross-darwin_aarch64
PYTEST := uv run --project ../tests --locked --python 3.12 pytest -v
SUITE := ../tests/test_examples.py

.PHONY: all clean cross $(EXAMPLES) $(CROSS_TARGETS)

all:
	$(PYTEST) $(SUITE)

$(EXAMPLES):
	$(PYTEST) '$(SUITE)::test_example[$@]'

cross:
	$(PYTEST) $(SUITE)::test_cross

$(CROSS_TARGETS):
	CROSS_TARGET=$(@:cross-%=%) $(PYTEST) $(SUITE)::test_cross

clean:
	@for ex in $(EXAMPLES); do \
		(cd $$ex && bazel clean --expunge) || exit 1; \
	done
