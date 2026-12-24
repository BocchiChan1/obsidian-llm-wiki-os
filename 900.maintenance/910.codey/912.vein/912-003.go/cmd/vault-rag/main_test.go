package main

import (
	"os"
	"path/filepath"
	"testing"
)

func TestStemKoTokenAndTokenize(t *testing.T) {
	if got := stemKoToken("규칙에서는"); got != "규칙" {
		t.Fatalf("stemKoToken(규칙에서는) = %q, want 규칙", got)
	}
	primary, perTok, _ := tokenize("보안 검사 규칙", fallbackSynonyms, nil)
	if len(primary) < 2 {
		t.Fatalf("expected >=2 primary tokens, got %v", primary)
	}
	if len(perTok["보안"]) == 0 {
		t.Fatalf("expected synonym expansion for 보안, got %v", perTok)
	}
}

func TestRunSearchOnTempTSV(t *testing.T) {
	tmp := t.TempDir()
	row := "921-core\t,.md.rag.registry.921.skill-core.md\t900.maintenance/920.prompt/921.skill\t900.maintenance/920.prompt/921.skill/,.ruskill.security.md\t,.ruskill.security.md\tsec0000001\truskill\tSecurity Gate\t9-layer secret scanner policy\tsecurity gitleaks kingfisher\t\t10\t1\t1.45\tS\t20261224\tsecret scan pii\n"
	if err := os.WriteFile(filepath.Join(tmp, ",.tsv.rag-registry.tsv"), []byte(row), 0o644); err != nil {
		t.Fatalf("write tsv: %v", err)
	}
	code := runSearch(tmp, "900.maintenance/910.codey/914.data", "security kingfisher", "", "A", 5, true)
	if code != 0 {
		t.Fatalf("runSearch returned %d, want 0", code)
	}
}
