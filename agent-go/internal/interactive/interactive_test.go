package interactive

import "testing"

func TestDAEscapeFiltering(t *testing.T) {
	inOut := "hello\x1b[cworld\x1b[>0c!\x1b]11;?\x07ok"
	if got := daQueryRe.ReplaceAllString(inOut, ""); got != "helloworld!ok" {
		t.Fatalf("unexpected daQueryRe output: %q", got)
	}

	inResp := "ls\x1b[?62;4c\x1b[1;24R\r"
	if got := daRespRe.ReplaceAllString(inResp, ""); got != "ls\r" {
		t.Fatalf("unexpected daRespRe output: %q", got)
	}
}

func TestTailString(t *testing.T) {
	if got := tailString(nil, 10); got != "" {
		t.Fatalf("expected empty string for nil, got %q", got)
	}
	if got := tailString([]byte("abcdef"), 0); got != "" {
		t.Fatalf("expected empty string for maxBytes=0, got %q", got)
	}
	if got := tailString([]byte("abcdef"), 10); got != "abcdef" {
		t.Fatalf("expected full string, got %q", got)
	}
	if got := tailString([]byte("abcdefghij"), 4); got != "ghij" {
		t.Fatalf("expected last 4 bytes, got %q", got)
	}
}
