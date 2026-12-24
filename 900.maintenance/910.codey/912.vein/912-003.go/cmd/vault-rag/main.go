package main

import (
	"bytes"
	"encoding/json"
	"fmt"
	"math"
	"os"
	"os/exec"
	"path/filepath"
	"runtime"
	"sort"
	"strconv"
	"strings"
	"sync"
	"time"
	"unicode"
)

type Hit struct {
	Score         float64  `json:"score"`
	Grade         string   `json:"grade"`
	QualityScore  float64  `json:"quality_score"`
	Shard         string   `json:"shard"`
	RegistryFile  string   `json:"registry_file"`
	FileID        string   `json:"file_id"`
	RelPath       string   `json:"rel_path"`
	LogicalFolder string   `json:"logical_folder"`
	Filename      string   `json:"filename"`
	DocType       string   `json:"doc_type"`
	Desc          string   `json:"desc"`
	Outlinks      []string `json:"outlinks"`
	mtimeDay      int
}

type RelatedHit struct {
	Grade        string  `json:"grade"`
	QualityScore float64 `json:"quality_score"`
	Shard        string  `json:"shard"`
	FileID       string  `json:"file_id"`
	RelPath      string  `json:"rel_path"`
	Filename     string  `json:"filename"`
	Desc         string  `json:"desc"`
}

type SearchResult struct {
	OK          bool         `json:"ok"`
	Engine      string       `json:"engine"`
	Query       string       `json:"query"`
	ShardFilter string       `json:"shard_filter"`
	MinGrade    string       `json:"min_grade"`
	ElapsedMs   float64      `json:"elapsed_ms"`
	HitCount    int          `json:"hit_count"`
	Hits        []Hit        `json:"hits"`
	Related1Hop []RelatedHit `json:"related_1hop,omitempty"`
	Error       string       `json:"error,omitempty"`
}

type dfTable struct {
	TotalDocs int            `json:"total_docs"`
	DF        map[string]int `json:"df"`
}

type phraseTrigger struct {
	All   []string `json:"all"`
	Boost []string `json:"boost"`
}

type conceptTable struct {
	Concepts       map[string][]string `json:"concepts"`
	PhraseTriggers []phraseTrigger     `json:"phrase_triggers"`
}

var gradeOrder = map[string]int{"S": 4, "A": 3, "B": 2, "C": 1}

var fallbackSynonyms = map[string][]string{
	"네이밍":  {"naming", "pmest", "txskill", "rename"},
	"파일명":  {"naming", "pmest", "filename", "rename"},
	"규칙":   {"ruskill", "constitution", "rule", "policy"},
	"백업":   {"backup", "kopia", "syncthing", "sync"},
	"용량":   {"storage", "tier", "disk", "cleanup"},
	"스킬":   {"skill", "utrskill", "taskill", "cskill", "corskill", "wfskill"},
	"검색":   {"research", "rag", "registry", "fastgrep", "search"},
	"클라우드": {"cloud", "gpu", "colab", "modal", "api"},
	"보안":   {"security", "gitleaks", "trufflehog", "kingfisher", "audit"},
}

var koSuffixes = []string{
	"에서는", "으로는", "에게는", "한테서", "에서도", "으로도", "부터는", "까지는",
	"이라면", "이라고", "이라는", "하면서", "하는데", "하려면", "모으는", "만드는",
	"고치는", "바꾸는", "안되는", "에서", "으로", "에게", "한테", "까지", "부터",
	"처럼", "보다", "하고", "이나", "라도", "이랑", "하며", "해서", "되면", "하는",
	"되는", "있는", "없는", "찾는", "쓰는", "보는", "안됨", "안돼",
	"은", "는", "이", "가", "을", "를", "의", "에", "도", "만", "와", "과", "로", "며", "고",
}

var queryFiller = map[string]bool{
	"하는": true, "되는": true, "있는": true, "없는": true, "모으는": true,
	"찾는": true, "쓰는": true, "보는": true, "만드는": true, "어떻게": true,
	"어디": true, "무엇": true, "관련": true, "대해": true, "대한": true,
	"에서": true, "으로": true, "거야": true, "뭐야": true,
}

var shardFiles = map[string]string{
	"000-index": ",.md.rag.registry.000-index.md",
	"index":     ",.md.rag.registry.000-index.md",
	"master":    ",.md.rag.registry.000-index.md",
	"000":       ",.md.rag.registry.000.md",
	"100":       ",.md.rag.registry.100.md",
	"200":       ",.md.rag.registry.200.md",
	"300":       ",.md.rag.registry.300.md",
	"400":       ",.md.rag.registry.400.md",
	"500":       ",.md.rag.registry.500.md",
	"900":       ",.md.rag.registry.900.md",
	"911":       ",.md.rag.registry.911.test.md",
	"912-001":   ",.md.rag.registry.912-001.py.md",
	"912-vein":  ",.md.rag.registry.912.vein-assets.md",
	"913":       ",.md.rag.registry.913.shell.md",
	"914":       ",.md.rag.registry.914.data.md",
	"915":       ",.md.rag.registry.915.code-harness.md",
	"916":       ",.md.rag.registry.916.tools.md",
	"921-core":  ",.md.rag.registry.921.skill-core.md",
	"921-000":   ",.md.rag.registry.921-000.cskill.md",
	"930":       ",.md.rag.registry.930.agent.md",
	"940":       ",.md.rag.registry.940.llm-wiki.md",
}

func isVaultRoot(dir string) bool {
	for _, marker := range []string{"VAULT.md", "space.md", "900.maintenance"} {
		if _, err := os.Stat(filepath.Join(dir, marker)); err == nil {
			return true
		}
	}
	return false
}

func resolveVaultRoot() string {
	for _, key := range []string{"OBSIDIAN_VAULT_ROOT", "VAULT_ROOT"} {
		if env := strings.TrimSpace(os.Getenv(key)); env != "" {
			if st, err := os.Stat(env); err == nil && st.IsDir() {
				return env
			}
		}
	}
	for _, start := range []string{func() string { d, _ := os.Getwd(); return d }(), func() string { e, _ := os.Executable(); return filepath.Dir(e) }()} {
		cur := start
		for i := 0; i < 10 && cur != ""; i++ {
			if isVaultRoot(cur) {
				return cur
			}
			parent := filepath.Dir(cur)
			if parent == cur {
				break
			}
			cur = parent
		}
	}
	d, _ := os.Getwd()
	return d
}

func findChildByPrefix(dir, pfx string) string {
	ents, err := os.ReadDir(dir)
	if err != nil {
		return ""
	}
	for _, e := range ents {
		if e.IsDir() && strings.HasPrefix(e.Name(), pfx) {
			return e.Name()
		}
	}
	return ""
}

func resolveRagDir(vault string) (string, string) {
	d900 := findChildByPrefix(vault, "900.")
	d910 := findChildByPrefix(filepath.Join(vault, d900), "910.")
	d912 := findChildByPrefix(filepath.Join(vault, d900, d910), "912.")
	d912008 := findChildByPrefix(filepath.Join(vault, d900, d910, d912), "912-008.")
	d914 := findChildByPrefix(filepath.Join(vault, d900, d910), "914.")
	dataRel := d900 + "/" + d910 + "/" + d914

	mapPath := filepath.Join(vault, d900, d910, d912, d912008, ",.json.folder-file-id-map.json")
	if raw, err := os.ReadFile(mapPath); err == nil {
		var obj map[string]any
		if json.Unmarshal(raw, &obj) == nil {
			if idMap, ok := obj["id_to_path"].(map[string]any); ok {
				if p, ok2 := idMap["8rhnifpzxq"].(string); ok2 && p != "" {
					dataRel = strings.ReplaceAll(p, `\`, "/")
				}
			}
		}
	}
	return filepath.Join(vault, filepath.FromSlash(dataRel), "rag-registry"), dataRel
}

func resolvePyEngine(vault string) string {
	d900 := findChildByPrefix(vault, "900.")
	d910 := findChildByPrefix(filepath.Join(vault, d900), "910.")
	d912 := findChildByPrefix(filepath.Join(vault, d900, d910), "912.")
	d912001 := findChildByPrefix(filepath.Join(vault, d900, d910, d912), "912-001.")
	return filepath.Join(vault, d900, d910, d912, d912001, ",.py.rag.registry-engine.py")
}

func loadDF(ragDir string) (int, map[string]int) {
	raw, err := os.ReadFile(filepath.Join(ragDir, ",.json.rag-registry-df.json"))
	if err != nil {
		return 13000, map[string]int{}
	}
	var dt dfTable
	if json.Unmarshal(raw, &dt) != nil || dt.TotalDocs <= 0 {
		return 13000, map[string]int{}
	}
	return dt.TotalDocs, dt.DF
}

func loadConcepts(ragDir string) (map[string][]string, []phraseTrigger) {
	raw, err := os.ReadFile(filepath.Join(ragDir, ",.json.rag-registry-concepts.json"))
	if err != nil {
		return fallbackSynonyms, nil
	}
	var ct conceptTable
	if json.Unmarshal(raw, &ct) != nil || len(ct.Concepts) == 0 {
		return fallbackSynonyms, nil
	}
	return ct.Concepts, ct.PhraseTriggers
}

func idfOf(tok string, totalN int, df map[string]int) float64 {
	c := df[tok]
	if c < 1 {
		c = 1
	}
	return math.Log(float64(totalN+1)/float64(c+1)) + 1.0
}

func hasHangul(s string) bool {
	for _, r := range s {
		if r >= 0xAC00 && r <= 0xD7A3 {
			return true
		}
	}
	return false
}

func stemKoToken(tok string) string {
	t := strings.ToLower(strings.TrimSpace(tok))
	if len([]rune(t)) < 3 || !hasHangul(t) {
		return t
	}
	for _, sfx := range koSuffixes {
		if strings.HasSuffix(t, sfx) {
			cand := strings.TrimSuffix(t, sfx)
			if len([]rune(cand)) >= 2 && hasHangul(cand) {
				return cand
			}
		}
	}
	return t
}

func tokenize(query string, concepts map[string][]string, triggers []phraseTrigger) ([]string, map[string][]string, []string) {
	var rawToks []string
	var buf strings.Builder
	flush := func() {
		if buf.Len() > 0 {
			s := strings.ToLower(buf.String())
			if len([]rune(s)) >= 2 {
				rawToks = append(rawToks, s)
			}
			buf.Reset()
		}
	}
	for _, r := range query {
		if unicode.IsLetter(r) || unicode.IsDigit(r) || r == '.' || r == '-' || r == '_' {
			buf.WriteRune(r)
		} else {
			flush()
		}
	}
	flush()

	seenP := map[string]bool{}
	seenE := map[string]bool{}
	perTok := map[string][]string{}
	var primary, expanded []string
	allForPhrase := make([]string, 0, len(rawToks)*2)

	for _, raw := range rawToks {
		allForPhrase = append(allForPhrase, raw)
		if queryFiller[raw] {
			continue
		}
		tok := stemKoToken(raw)
		allForPhrase = append(allForPhrase, tok)
		if queryFiller[tok] {
			continue
		}
		if !seenP[tok] {
			primary = append(primary, tok)
			seenP[tok] = true
		}
		seenSyn := map[string]bool{}
		var synsFor []string
		addSyn := func(sy string) {
			if sy == "" || seenSyn[sy] {
				return
			}
			seenSyn[sy] = true
			synsFor = append(synsFor, sy)
			if !seenP[sy] && !seenE[sy] {
				expanded = append(expanded, sy)
				seenE[sy] = true
			}
		}
		if raw != tok {
			seenSyn[raw] = true
			synsFor = append(synsFor, raw)
		}
		if syns, ok := concepts[tok]; ok {
			for _, sy := range syns {
				addSyn(sy)
			}
		} else if raw != tok {
			if syns, ok2 := concepts[raw]; ok2 {
				for _, sy := range syns {
					addSyn(sy)
				}
			}
		}
		if len(synsFor) < 6 && hasHangul(tok) && len([]rune(tok)) >= 4 {
			for k, syns := range concepts {
				if len([]rune(k)) >= 2 && k != tok && hasHangul(k) && strings.Contains(tok, k) {
					for i, sy := range syns {
						if i >= 4 {
							break
						}
						addSyn(sy)
					}
					if len(synsFor) >= 10 {
						break
					}
				}
			}
		}
		if len(synsFor) > 12 {
			synsFor = synsFor[:12]
		}
		perTok[tok] = synsFor
	}

	// Phrase triggers: prepend boosted terms
	var phraseBoosts []string
	seenPB := map[string]bool{}
	for _, tr := range triggers {
		allMatched := true
		for _, req := range tr.All {
			found := false
			for _, t := range allForPhrase {
				if strings.Contains(t, req) {
					found = true
					break
				}
			}
			if !found {
				allMatched = false
				break
			}
		}
		if allMatched {
			for _, b := range tr.Boost {
				if !seenPB[b] {
					phraseBoosts = append(phraseBoosts, b)
					seenPB[b] = true
				}
			}
		}
	}
	if len(phraseBoosts) > 0 {
		for i := len(phraseBoosts) - 1; i >= 0; i-- {
			pb := phraseBoosts[i]
			if !seenP[pb] && !seenE[pb] {
				expanded = append([]string{pb}, expanded...)
				seenE[pb] = true
			}
			for _, pt := range primary {
				perTok[pt] = append([]string{pb}, perTok[pt]...)
			}
		}
	}

	return primary, perTok, expanded
}

func fastAsciiLowerCopy(src []byte) []byte {
	dst := make([]byte, len(src))
	for i, b := range src {
		if b >= 'A' && b <= 'Z' {
			dst[i] = b + 32
		} else {
			dst[i] = b
		}
	}
	return dst
}

func collect1HopRelated(rawBytes []byte, spans []struct{ start, end int }, hits []Hit, limit int) []RelatedHit {
	wantFids := map[string]bool{}
	seenPaths := map[string]bool{}
	for _, h := range hits {
		seenPaths[h.RelPath] = true
	}
	maxSrc := len(hits)
	if maxSrc > 3 {
		maxSrc = 3
	}
	for i := 0; i < maxSrc; i++ {
		for _, rawOl := range hits[i].Outlinks {
			fid := strings.ToLower(strings.TrimSpace(strings.SplitN(rawOl, "|", 2)[0]))
			if fid != "" {
				wantFids[fid] = true
			}
		}
	}
	if len(wantFids) == 0 {
		return nil
	}
	var cands []RelatedHit
	for _, sp := range spans {
		line := string(rawBytes[sp.start:sp.end])
		cols := strings.Split(line, "\t")
		if len(cols) < 16 {
			continue
		}
		fidLow := strings.ToLower(cols[5])
		if !wantFids[fidLow] || cols[6] == "folder" || seenPaths[cols[3]] {
			continue
		}
		seenPaths[cols[3]] = true
		qScore, _ := strconv.ParseFloat(cols[13], 64)
		desc := cols[8]
		if desc == "" {
			desc = cols[7]
		}
		cands = append(cands, RelatedHit{
			Grade:        cols[14],
			QualityScore: math.Round(qScore*1000) / 1000,
			Shard:        cols[0],
			FileID:       cols[5],
			RelPath:      cols[3],
			Filename:     cols[4],
			Desc:         desc,
		})
	}
	sort.Slice(cands, func(i, j int) bool {
		return cands[i].QualityScore > cands[j].QualityScore
	})
	if len(cands) > limit {
		cands = cands[:limit]
	}
	return cands
}

func runSearch(ragDir, dataRel, query, shard, minGrade string, top int, asJSON bool) int {
	t0 := time.Now()
	tsvPath := filepath.Join(ragDir, ",.tsv.rag-registry.tsv")
	rawBytes, err := os.ReadFile(tsvPath)
	if err != nil {
		res := SearchResult{OK: false, Engine: "0-ai-go-v3", Query: query, Error: "TSV index missing; run `trag build`"}
		b, _ := json.MarshalIndent(res, "", "  ")
		fmt.Println(string(b))
		return 1
	}

	concepts, triggers := loadConcepts(ragDir)
	primary, perTokSyns, expanded := tokenize(query, concepts, triggers)
	if len(primary) == 0 {
		res := SearchResult{OK: true, Engine: "0-ai-go-v3", Query: query, ShardFilter: "all", MinGrade: "all"}
		b, _ := json.MarshalIndent(res, "", "  ")
		fmt.Println(string(b))
		return 0
	}
	totalN, dfMap := loadDF(ragDir)
	pIDFs := make([]float64, len(primary))
	totalIDF := 0.0
	for i, t := range primary {
		w := idfOf(t, totalN, dfMap)
		pIDFs[i] = w
		totalIDF += w
	}

	qLow := strings.ToLower(strings.TrimSpace(query))
	wantFolder := strings.Contains(qLow, "folder") || strings.Contains(qLow, "폴더노트")
	minGVal := gradeOrder[strings.ToUpper(minGrade)]
	expCap := expanded
	if len(expCap) > 14 {
		expCap = expCap[:14]
	}

	needles := make([][]byte, 0, len(primary)+len(expCap))
	for _, t := range primary {
		needles = append(needles, []byte(t))
	}
	for _, t := range expCap {
		needles = append(needles, []byte(t))
	}

	lowBytes := fastAsciiLowerCopy(rawBytes)
	spans := make([]struct{ start, end int }, 0, 15000)
	pos := 0
	n := len(rawBytes)
	for pos < n {
		nl := bytes.IndexByte(rawBytes[pos:], '\n')
		if nl < 0 {
			spans = append(spans, struct{ start, end int }{pos, n})
			break
		}
		spans = append(spans, struct{ start, end int }{pos, pos + nl})
		pos += nl + 1
	}

	workers := runtime.GOMAXPROCS(0)
	if workers > 8 {
		workers = 8
	}
	if workers < 1 {
		workers = 1
	}
	chunk := (len(spans) + workers - 1) / workers
	partHits := make([][]Hit, workers)
	var wg sync.WaitGroup
	for w := 0; w < workers; w++ {
		lo := w * chunk
		if lo >= len(spans) {
			break
		}
		hi := lo + chunk
		if hi > len(spans) {
			hi = len(spans)
		}
		wg.Add(1)
		go func(idx, lo, hi int) {
			defer wg.Done()
			var local []Hit
			for i := lo; i < hi; i++ {
				sp := spans[i]
				lowLine := lowBytes[sp.start:sp.end]
				if len(lowLine) == 0 {
					continue
				}
				matchedAny := false
				for _, nd := range needles {
					if bytes.Contains(lowLine, nd) {
						matchedAny = true
						break
					}
				}
				if !matchedAny {
					continue
				}
				cols := strings.Split(string(rawBytes[sp.start:sp.end]), "\t")
				if len(cols) < 16 {
					continue
				}
				sid := cols[0]
				if shard != "" && sid != shard && !strings.HasPrefix(sid, shard) {
					continue
				}
				grade := cols[14]
				if minGVal > 0 && gradeOrder[grade] < minGVal {
					continue
				}
				fnLow := strings.ToLower(cols[4])
				fidLow := strings.ToLower(cols[5])
				docType := cols[6]
				alLow := strings.ToLower(cols[7])
				deLow := strings.ToLower(cols[8])
				htLow := strings.ToLower(cols[9])
				flLow := strings.ToLower(cols[2])
				olLow := strings.ToLower(cols[10])
				bkLow := ""
				if len(cols) >= 17 {
					bkLow = strings.ToLower(cols[16])
				}

				matchedIDF := 0.0
				stemIDF := 0.0
				matchedCnt := 0
				for pi, t := range primary {
					w := pIDFs[pi]
					inName := strings.Contains(fnLow, t) || strings.Contains(alLow, t)
					inBlob := inName || strings.Contains(deLow, t) || strings.Contains(htLow, t) || strings.Contains(bkLow, t) || strings.Contains(flLow, t) || strings.Contains(fidLow, t) || strings.Contains(olLow, t)
					if inBlob {
						matchedIDF += w
						matchedCnt++
						if inName {
							stemIDF += w * 0.45
						}
						continue
					}
					synName := false
					synBlob := false
					for _, sy := range perTokSyns[t] {
						if strings.Contains(fnLow, sy) || strings.Contains(alLow, sy) {
							synName = true
							synBlob = true
							break
						}
						if strings.Contains(deLow, sy) || strings.Contains(htLow, sy) || strings.Contains(bkLow, sy) || strings.Contains(flLow, sy) || strings.Contains(olLow, sy) {
							synBlob = true
						}
					}
					if synBlob {
						matchedIDF += w * 0.74
						matchedCnt++
						if synName {
							stemIDF += w * 0.30
						}
					}
				}
				eHits := 0
				for _, sy := range expCap {
					if strings.Contains(fnLow, sy) || strings.Contains(alLow, sy) || strings.Contains(deLow, sy) || strings.Contains(htLow, sy) || strings.Contains(bkLow, sy) {
						eHits++
					}
				}
				if matchedIDF == 0 && eHits == 0 {
					continue
				}

				coverage := matchedIDF / math.Max(0.1, totalIDF)
				covCurve := math.Pow(coverage, 1.55)
				relScore := covCurve*14.5 + stemIDF*0.95 + math.Min(4.2, float64(eHits)*0.75)
				if qLow != "" {
					if strings.Contains(fnLow, qLow) || strings.Contains(alLow, qLow) {
						relScore += 5.5
					}
					if qLow == fidLow {
						relScore += 14.0
					}
				}
				if len(primary) >= 3 && matchedCnt <= 1 {
					relScore *= 0.40
				}

				qScore, _ := strconv.ParseFloat(cols[13], 64)
				if qScore <= 0 {
					qScore = 1.0
				}
				qMult := 0.55 + 0.45*qScore
				folderMult := 1.0
				if docType == "folder" && !wantFolder {
					folderMult = 0.42
				}
				if strings.Contains(fnLow, ",.wiki.refinery.query.") {
					folderMult *= 0.42
				}
				mtimeDay, _ := strconv.Atoi(cols[15])
				score := relScore * qMult * folderMult

				desc := cols[8]
				if desc == "" {
					desc = cols[7]
				}
				var ols []string
				if cols[10] != "" {
					ols = strings.Fields(cols[10])
				}
				local = append(local, Hit{
					Score:         math.Round(score*1000) / 1000,
					Grade:         grade,
					QualityScore:  math.Round(qScore*1000) / 1000,
					Shard:         sid,
					RegistryFile:  dataRel + "/rag-registry/" + cols[1],
					FileID:        cols[5],
					RelPath:       cols[3],
					LogicalFolder: cols[2],
					Filename:      cols[4],
					DocType:       docType,
					Desc:          desc,
					Outlinks:      ols,
					mtimeDay:      mtimeDay,
				})
			}
			partHits[idx] = local
		}(w, lo, hi)
	}
	wg.Wait()

	var hits []Hit
	for _, ph := range partHits {
		hits = append(hits, ph...)
	}

	sortHits := func() {
		sort.Slice(hits, func(i, j int) bool {
			if math.Abs(hits[i].Score-hits[j].Score) > 0.001 {
				return hits[i].Score > hits[j].Score
			}
			if hits[i].mtimeDay != hits[j].mtimeDay {
				return hits[i].mtimeDay > hits[j].mtimeDay
			}
			return hits[i].RelPath < hits[j].RelPath
		})
	}
	sortHits()

	// 1-hop graph boost for candidates linked from the #1 hit
	if len(hits) > 1 && len(hits[0].Outlinks) > 0 {
		top1Ols := map[string]bool{}
		for _, rawOl := range hits[0].Outlinks {
			fid := strings.ToLower(strings.TrimSpace(strings.SplitN(rawOl, "|", 2)[0]))
			if fid != "" {
				top1Ols[fid] = true
			}
		}
		if len(top1Ols) > 0 {
			changed := false
			for i := 1; i < len(hits); i++ {
				if hits[i].FileID != "" && top1Ols[strings.ToLower(hits[i].FileID)] {
					hits[i].Score = math.Round((hits[i].Score+1.25)*1000) / 1000
					changed = true
				}
			}
			if changed {
				sortHits()
			}
		}
	}

	if top < 1 {
		top = 8
	}
	if len(hits) > top {
		hits = hits[:top]
	}
	related1Hop := collect1HopRelated(rawBytes, spans, hits, 3)

	elapsed := math.Round(float64(time.Since(t0).Microseconds())/10.0) / 100.0
	sf := shard
	if sf == "" {
		sf = "all"
	}
	mg := strings.ToUpper(minGrade)
	if mg == "" {
		mg = "all"
	}
	res := SearchResult{
		OK:          true,
		Engine:      "0-ai-go-v3",
		Query:       query,
		ShardFilter: sf,
		MinGrade:    mg,
		ElapsedMs:   elapsed,
		HitCount:    len(hits),
		Hits:        hits,
		Related1Hop: related1Hop,
	}
	if asJSON {
		b, _ := json.MarshalIndent(res, "", "  ")
		fmt.Println(string(b))
		return 0
	}
	fmt.Printf("[0-AI Quality RAG v3] '%s' (%d hits in %.2f ms)\n", res.Query, res.HitCount, res.ElapsedMs)
	for i, h := range res.Hits {
		fidTag := ""
		if h.FileID != "" {
			fidTag = "[" + h.FileID + "] "
		}
		fmt.Printf("  %d. [%s|Q=%.2f|%s] %s %s(score=%.2f)\n", i+1, h.Grade, h.QualityScore, h.Shard, h.RelPath, fidTag, h.Score)
		if h.Desc != "" {
			d := h.Desc
			if len([]rune(d)) > 115 {
				d = string([]rune(d)[:115]) + "…"
			}
			fmt.Printf("     %s\n", d)
		}
	}
	if len(res.Related1Hop) > 0 {
		fmt.Println("  [1-hop 연결 문서]")
		for _, r := range res.Related1Hop {
			fmt.Printf("    -> [%s|%s] %s [%s]\n", r.Grade, r.Shard, r.RelPath, r.FileID)
		}
	}
	return 0
}

func runShard(ragDir, sid string, head int) int {
	fn, ok := shardFiles[sid]
	if !ok {
		for k, v := range shardFiles {
			if strings.HasPrefix(k, sid) {
				fn = v
				ok = true
				break
			}
		}
	}
	if !ok {
		fmt.Fprintf(os.Stderr, "Unknown shard '%s'. Use: 000-index, 000..500, 900, 911, 912-001, 912-vein, 913, 914, 915, 916, 921-core, 921-000, 930, 940\n", sid)
		return 2
	}
	p := filepath.Join(ragDir, fn)
	raw, err := os.ReadFile(p)
	if err != nil {
		fmt.Fprintf(os.Stderr, "Shard file missing: %s\n", p)
		return 1
	}
	lines := strings.Split(strings.ReplaceAll(string(raw), "\r\n", "\n"), "\n")
	if head < 1 {
		head = 150
	}
	limit := head
	if limit > len(lines) {
		limit = len(lines)
	}
	for i := 0; i < limit; i++ {
		fmt.Println(lines[i])
	}
	if len(lines) > limit {
		fmt.Printf("... (%d more lines in %s)\n", len(lines)-limit, fn)
	}
	return 0
}

func runPyDelegate(vault string, pyArgs []string) int {
	pyScript := resolvePyEngine(vault)
	fullArgs := append([]string{"-B", "-X", "utf8", pyScript}, pyArgs...)
	c := exec.Command("python", fullArgs...)
	c.Stdout = os.Stdout
	c.Stderr = os.Stderr
	if err := c.Run(); err != nil {
		return 1
	}
	return 0
}

func main() {
	args := os.Args[1:]
	if len(args) == 0 || args[0] == "-h" || args[0] == "--help" {
		fmt.Println("vault-rag v3 — Ultra-Fast 0-AI Semantic+Graph Quality-Ranked Outlink RAG Registry CLI")
		fmt.Println("Usage:")
		fmt.Println(`  trag "<query>" [--shard 921-core] [--min-grade A] [--top 8] [--json]`)
		fmt.Println(`  trag search "<query>" [--shard 921-core] [--min-grade A] [--top 8] [--json]`)
		fmt.Println("  trag similar <file_id|filename|path> [--shard 100] [--top 8] [--json]")
		fmt.Println("  trag dupes [--shard 100] [--threshold 0.55] [--limit 25 | --top 25] [--json]")
		fmt.Println("  trag shard <id> [--head 150]")
		fmt.Println("  trag atlas [--compact] [--plane P1..P7] [--habits] [--mcp] [--rings] [--no-ports] [--json]")
		fmt.Println("  trag build | status")
		os.Exit(0)
	}

	vault := resolveVaultRoot()
	ragDir, dataRel := resolveRagDir(vault)
	cmd := args[0]

	switch cmd {
	case "build", "similar", "dupes", "atlas":
		os.Exit(runPyDelegate(vault, args))
	case "status":
		raw, err := os.ReadFile(filepath.Join(ragDir, ",.json.rag-registry-meta.json"))
		if err != nil {
			fmt.Println(`{"ok":false,"error":"not built"}`)
			os.Exit(1)
		}
		fmt.Print(string(raw))
		os.Exit(0)
	case "shard":
		sid := "000-index"
		head := 150
		for i := 1; i < len(args); i++ {
			if args[i] == "--head" && i+1 < len(args) {
				if v, err := strconv.Atoi(args[i+1]); err == nil {
					head = v
				}
				i++
			} else if !strings.HasPrefix(args[i], "-") {
				sid = args[i]
			}
		}
		os.Exit(runShard(ragDir, sid, head))
	default:
		startIdx := 0
		if cmd == "search" {
			startIdx = 1
		}
		var qParts []string
		shard := ""
		minGrade := ""
		top := 8
		asJSON := false
		for i := startIdx; i < len(args); i++ {
			a := args[i]
			switch {
			case a == "--json":
				asJSON = true
			case (a == "--shard" || a == "-s") && i+1 < len(args):
				shard = args[i+1]
				i++
			case (a == "--min-grade" || a == "--grade" || a == "-g") && i+1 < len(args):
				minGrade = args[i+1]
				i++
			case (a == "--top" || a == "-k") && i+1 < len(args):
				if v, err := strconv.Atoi(args[i+1]); err == nil {
					top = v
				}
				i++
			case strings.HasPrefix(a, "--shard="):
				shard = strings.TrimPrefix(a, "--shard=")
			case strings.HasPrefix(a, "--min-grade="):
				minGrade = strings.TrimPrefix(a, "--min-grade=")
			case strings.HasPrefix(a, "--grade="):
				minGrade = strings.TrimPrefix(a, "--grade=")
			case strings.HasPrefix(a, "--top="):
				if v, err := strconv.Atoi(strings.TrimPrefix(a, "--top=")); err == nil {
					top = v
				}
			case !strings.HasPrefix(a, "-"):
				qParts = append(qParts, a)
			}
		}
		query := strings.Join(qParts, " ")
		os.Exit(runSearch(ragDir, dataRel, query, shard, minGrade, top, asJSON))
	}
}
