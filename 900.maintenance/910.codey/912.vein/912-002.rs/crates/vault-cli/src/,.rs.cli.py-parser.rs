#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum PySymbolKind {
    Def,
    Class,
}

#[derive(Debug, Clone, PartialEq, Eq)]
pub struct PySymbol {
    pub kind: PySymbolKind,
    pub name: String,
    pub args: Vec<String>,
    pub start_line: usize,      // 1-based
    pub header_end_line: usize, // 1-based
    pub end_line: usize,        // 1-based
    pub indent: usize,
}

#[derive(Debug, Clone, PartialEq, Eq)]
pub struct PyClassEntry {
    pub symbol: PySymbol,
    pub methods: Vec<PySymbol>,
}

#[derive(Debug, Clone, PartialEq, Eq)]
pub enum PyTopItem {
    Func(PySymbol),
    Class(PyClassEntry),
}

#[derive(Debug, Clone, PartialEq, Eq)]
pub struct PyOutline {
    pub module_doc: Option<String>,
    pub top_items: Vec<PyTopItem>,
    pub all_symbols: Vec<PySymbol>,
}

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
enum QuoteKind {
    SingleSingle,
    SingleDouble,
    TripleSingle,
    TripleDouble,
}

#[derive(Debug, Clone, Copy)]
struct LineLex {
    starts_logical_stmt: bool,
    indent: usize,
    is_blank_or_comment: bool,
}

fn line_clean<'a>(lines: &[&'a str], idx: usize) -> &'a str {
    if idx == 0 {
        lines[0].strip_prefix('\u{feff}').unwrap_or(lines[0])
    } else {
        lines[idx]
    }
}

fn compute_indent(line: &str) -> usize {
    let mut col = 0usize;
    for ch in line.chars() {
        match ch {
            ' ' => col += 1,
            '\t' => col = (col / 8 + 1) * 8,
            _ => break,
        }
    }
    col
}

fn scan_lines_lex(lines: &[&str]) -> Vec<LineLex> {
    let mut out = Vec::with_capacity(lines.len());
    let mut in_quote: Option<QuoteKind> = None;
    let mut bracket_depth: usize = 0;
    let mut prev_backslash_cont = false;

    for idx in 0..lines.len() {
        let line = line_clean(lines, idx);
        let in_string_at_start = in_quote.is_some();
        let starts_logical_stmt = !in_string_at_start && bracket_depth == 0 && !prev_backslash_cont;
        let indent = compute_indent(line);
        let trimmed = line.trim_start_matches([' ', '\t']);
        let is_blank_or_comment =
            !in_string_at_start && (trimmed.is_empty() || trimmed.starts_with('#'));

        out.push(LineLex {
            starts_logical_stmt,
            indent,
            is_blank_or_comment,
        });

        let mut byte_idx = 0usize;
        let mut last_non_ws_was_backslash = false;
        let mut hit_comment = false;

        while byte_idx < line.len() {
            let rest = &line[byte_idx..];
            let Some(ch) = rest.chars().next() else {
                break;
            };

            if let Some(q) = in_quote {
                if ch == '\\' {
                    byte_idx += 1;
                    if byte_idx < line.len() {
                        if let Some(next_ch) = line[byte_idx..].chars().next() {
                            byte_idx += next_ch.len_utf8();
                        }
                    } else {
                        last_non_ws_was_backslash = true;
                    }
                    continue;
                }
                match q {
                    QuoteKind::TripleDouble if rest.starts_with("\"\"\"") => {
                        in_quote = None;
                        byte_idx += 3;
                        continue;
                    }
                    QuoteKind::TripleSingle if rest.starts_with("'''") => {
                        in_quote = None;
                        byte_idx += 3;
                        continue;
                    }
                    QuoteKind::SingleDouble if ch == '"' => {
                        in_quote = None;
                        byte_idx += 1;
                        continue;
                    }
                    QuoteKind::SingleSingle if ch == '\'' => {
                        in_quote = None;
                        byte_idx += 1;
                        continue;
                    }
                    _ => {}
                }
                byte_idx += ch.len_utf8();
            } else {
                if ch == '#' {
                    hit_comment = true;
                    break;
                }
                if rest.starts_with("\"\"\"") {
                    in_quote = Some(QuoteKind::TripleDouble);
                    last_non_ws_was_backslash = false;
                    byte_idx += 3;
                    continue;
                }
                if rest.starts_with("'''") {
                    in_quote = Some(QuoteKind::TripleSingle);
                    last_non_ws_was_backslash = false;
                    byte_idx += 3;
                    continue;
                }
                if ch == '"' {
                    in_quote = Some(QuoteKind::SingleDouble);
                    last_non_ws_was_backslash = false;
                    byte_idx += 1;
                    continue;
                }
                if ch == '\'' {
                    in_quote = Some(QuoteKind::SingleSingle);
                    last_non_ws_was_backslash = false;
                    byte_idx += 1;
                    continue;
                }
                match ch {
                    '(' | '[' | '{' => {
                        bracket_depth += 1;
                        last_non_ws_was_backslash = false;
                    }
                    ')' | ']' | '}' => {
                        bracket_depth = bracket_depth.saturating_sub(1);
                        last_non_ws_was_backslash = false;
                    }
                    '\\' => {
                        last_non_ws_was_backslash = true;
                    }
                    ' ' | '\t' | '\r' => {}
                    _ => {
                        last_non_ws_was_backslash = false;
                    }
                }
                byte_idx += ch.len_utf8();
            }
        }

        if matches!(
            in_quote,
            Some(QuoteKind::SingleSingle | QuoteKind::SingleDouble)
        ) && !last_non_ws_was_backslash
        {
            in_quote = None;
        }
        prev_backslash_cont = !hit_comment && in_quote.is_none() && last_non_ws_was_backslash;
    }

    out
}

fn extract_module_docstring(lines: &[&str]) -> Option<String> {
    let mut start_idx = None;
    for idx in 0..lines.len() {
        let line = line_clean(lines, idx);
        let trimmed = line.trim();
        if trimmed.is_empty() || trimmed.starts_with('#') {
            continue;
        }
        start_idx = Some(idx);
        break;
    }
    let idx = start_idx?;
    let line = line_clean(lines, idx);
    if compute_indent(line) != 0 {
        return None;
    }

    // Valid module docstring prefixes: "", "r", "R", "u", "U" (NOT b/f)
    let (is_raw, after_prefix) = if let Some(rest) = line.strip_prefix(['r', 'R']) {
        if rest.starts_with('"') || rest.starts_with('\'') {
            (true, rest)
        } else {
            return None;
        }
    } else if let Some(rest) = line.strip_prefix(['u', 'U']) {
        if rest.starts_with('"') || rest.starts_with('\'') {
            (false, rest)
        } else {
            return None;
        }
    } else if line.starts_with('"') || line.starts_with('\'') {
        (false, line)
    } else {
        return None;
    };

    let (quote_kind, delim_len) = if after_prefix.starts_with("\"\"\"") {
        (QuoteKind::TripleDouble, 3usize)
    } else if after_prefix.starts_with("'''") {
        (QuoteKind::TripleSingle, 3usize)
    } else if after_prefix.starts_with('"') {
        (QuoteKind::SingleDouble, 1usize)
    } else if after_prefix.starts_with('\'') {
        (QuoteKind::SingleSingle, 1usize)
    } else {
        return None;
    };

    let prefix_offset = line.len() - after_prefix.len();
    let mut cur_line = idx;
    let mut col = prefix_offset + delim_len;
    let mut content = String::new();
    let mut closed = false;
    let mut tail_after_close = "";

    while cur_line < lines.len() {
        let ln = line_clean(lines, cur_line);
        let mut escaped_eol = false;
        while col < ln.len() {
            let rest = &ln[col..];
            let Some(ch) = rest.chars().next() else {
                break;
            };
            if ch == '\\' {
                col += 1;
                if col < ln.len() {
                    let next_ch = ln[col..].chars().next().unwrap();
                    col += next_ch.len_utf8();
                    if is_raw {
                        content.push('\\');
                        content.push(next_ch);
                    } else {
                        match next_ch {
                            'n' => content.push('\n'),
                            't' => content.push('\t'),
                            'r' => content.push('\r'),
                            '\\' => content.push('\\'),
                            '\'' => content.push('\''),
                            '"' => content.push('"'),
                            other => {
                                content.push('\\');
                                content.push(other);
                            }
                        }
                    }
                } else {
                    // Escaped newline: in raw strings keep backslash+newline, in normal omit both
                    if is_raw {
                        content.push('\\');
                        content.push('\n');
                    }
                    escaped_eol = true;
                    break;
                }
                continue;
            }
            let is_end = match quote_kind {
                QuoteKind::TripleDouble => rest.starts_with("\"\"\""),
                QuoteKind::TripleSingle => rest.starts_with("'''"),
                QuoteKind::SingleDouble => ch == '"',
                QuoteKind::SingleSingle => ch == '\'',
            };
            if is_end {
                let end_col = col + delim_len;
                tail_after_close = &ln[end_col..];
                closed = true;
                break;
            }
            content.push(ch);
            col += ch.len_utf8();
        }
        if closed {
            break;
        }
        if !escaped_eol {
            if matches!(
                quote_kind,
                QuoteKind::SingleDouble | QuoteKind::SingleSingle
            ) {
                return None;
            }
            content.push('\n');
        }
        cur_line += 1;
        col = 0;
    }

    if !closed {
        return None;
    }

    let tail = tail_after_close.trim();
    if !tail.is_empty() && !tail.starts_with('#') && !tail.starts_with(';') {
        return None;
    }

    let trimmed = content.trim();
    if trimmed.is_empty() {
        return None;
    }
    trimmed.lines().next().map(|s| s.to_string())
}

fn strip_kw<'a>(s: &'a str, kw: &str) -> Option<&'a str> {
    let rest = s.strip_prefix(kw)?;
    let first = rest.chars().next()?;
    if first == ' ' || first == '\t' {
        Some(rest.trim_start_matches([' ', '\t']))
    } else {
        None
    }
}

fn is_ident_start(ch: char) -> bool {
    ch.is_alphabetic() || ch == '_'
}

fn is_ident_cont(ch: char) -> bool {
    ch.is_alphanumeric() || ch == '_'
}

fn parse_ident(s: &str) -> Option<(&str, &str)> {
    let mut chars = s.char_indices();
    let (_, first) = chars.next()?;
    if !is_ident_start(first) {
        return None;
    }
    let mut end = first.len_utf8();
    for (idx, ch) in chars {
        if is_ident_cont(ch) {
            end = idx + ch.len_utf8();
        } else {
            break;
        }
    }
    Some((&s[..end], &s[end..]))
}

fn has_code_outside_comment(s: &str) -> bool {
    let trimmed = s.trim_start_matches([' ', '\t']);
    !trimmed.is_empty() && !trimmed.starts_with('#')
}

struct Cursor<'a> {
    lines: &'a [&'a str],
    line_idx: usize,
    col: usize,
}

impl<'a> Cursor<'a> {
    fn new(lines: &'a [&'a str], line_idx: usize, col: usize) -> Self {
        Self {
            lines,
            line_idx,
            col,
        }
    }

    fn current_line(&self) -> Option<&'a str> {
        if self.line_idx < self.lines.len() {
            Some(line_clean(self.lines, self.line_idx))
        } else {
            None
        }
    }

    fn rest(&self) -> &'a str {
        match self.current_line() {
            Some(ln) if self.col <= ln.len() => &ln[self.col..],
            _ => "",
        }
    }

    fn advance_line(&mut self) -> bool {
        if self.line_idx + 1 < self.lines.len() {
            self.line_idx += 1;
            self.col = 0;
            true
        } else {
            self.line_idx = self.lines.len();
            self.col = 0;
            false
        }
    }

    /// Skip a string literal whose opening quote starts at `(self.line_idx, self.col)`.
    fn skip_string(&mut self, q: QuoteKind) {
        let delim_len = match q {
            QuoteKind::TripleDouble | QuoteKind::TripleSingle => 3,
            QuoteKind::SingleDouble | QuoteKind::SingleSingle => 1,
        };
        self.col += delim_len;
        while let Some(ln) = self.current_line() {
            let mut line_ended_with_escape = false;
            while self.col < ln.len() {
                let rest = &ln[self.col..];
                let Some(ch) = rest.chars().next() else {
                    break;
                };
                if ch == '\\' {
                    self.col += 1;
                    if self.col < ln.len() {
                        let next_ch = ln[self.col..].chars().next().unwrap();
                        self.col += next_ch.len_utf8();
                    } else {
                        line_ended_with_escape = true;
                    }
                    continue;
                }
                let is_end = match q {
                    QuoteKind::TripleDouble => rest.starts_with("\"\"\""),
                    QuoteKind::TripleSingle => rest.starts_with("'''"),
                    QuoteKind::SingleDouble => ch == '"',
                    QuoteKind::SingleSingle => ch == '\'',
                };
                if is_end {
                    self.col += delim_len;
                    return;
                }
                self.col += ch.len_utf8();
            }
            if matches!(q, QuoteKind::SingleDouble | QuoteKind::SingleSingle)
                && !line_ended_with_escape
            {
                return;
            }
            if !self.advance_line() {
                return;
            }
        }
    }

    fn skip_ws_and_comments(&mut self) {
        while let Some(ln) = self.current_line() {
            let mut moved_line = false;
            while self.col < ln.len() {
                let rest = &ln[self.col..];
                let ch = rest.chars().next().unwrap();
                match ch {
                    ' ' | '\t' | '\r' => {
                        self.col += 1;
                    }
                    '\\' => {
                        if ln[self.col + 1..].trim().is_empty() {
                            self.advance_line();
                            moved_line = true;
                            break;
                        }
                        return;
                    }
                    '#' => {
                        self.advance_line();
                        moved_line = true;
                        break;
                    }
                    _ => return,
                }
            }
            if !moved_line {
                if self.col >= ln.len() {
                    if !self.advance_line() {
                        return;
                    }
                } else {
                    return;
                }
            }
        }
    }

    fn skip_balanced_brackets(&mut self, open: char, close: char) {
        let mut depth = 0usize;
        while let Some(ln) = self.current_line() {
            while self.col < ln.len() {
                let rest = &ln[self.col..];
                let ch = rest.chars().next().unwrap();
                if ch == '#' {
                    break;
                }
                if rest.starts_with("\"\"\"") {
                    self.skip_string(QuoteKind::TripleDouble);
                    break;
                }
                if rest.starts_with("'''") {
                    self.skip_string(QuoteKind::TripleSingle);
                    break;
                }
                if ch == '"' {
                    self.skip_string(QuoteKind::SingleDouble);
                    continue;
                }
                if ch == '\'' {
                    self.skip_string(QuoteKind::SingleSingle);
                    continue;
                }
                self.col += ch.len_utf8();
                if ch == open {
                    depth += 1;
                } else if ch == close {
                    depth = depth.saturating_sub(1);
                    if depth == 0 {
                        return;
                    }
                }
            }
            if (self.col >= ln.len() || ln[self.col..].starts_with('#')) && !self.advance_line() {
                return;
            }
        }
    }

    /// Parse `(...)` parameter list of a Python `def` matching `[a.arg for a in node.args.args]`.
    fn parse_def_args(&mut self) -> Vec<String> {
        self.skip_ws_and_comments();
        // Python 3.12 generic type parameter list: `def foo[T](...):`
        if self.rest().starts_with('[') {
            self.skip_balanced_brackets('[', ']');
            self.skip_ws_and_comments();
        }
        if !self.rest().starts_with('(') {
            return Vec::new();
        }
        self.col += 1; // consume '('

        let mut args: Vec<String> = Vec::new();
        let mut current = String::new();
        let mut depth: usize = 0;
        let mut seen_colon_or_eq = false;
        let mut stop_collecting = false;
        let mut in_lambda = false;
        let mut prev_was_ident = false;

        let commit_param = |raw: &str, args: &mut Vec<String>, stop: &mut bool| {
            if *stop {
                return;
            }
            let s = raw.trim();
            if s.is_empty() {
                return;
            }
            if s == "/" {
                // Everything before `/` was `posonlyargs`, NOT `args.args`
                args.clear();
                return;
            }
            if s.starts_with('*') {
                // `*`, `*args`, `**kwargs` and subsequent kwonlyargs are NOT in `args.args`
                *stop = true;
                return;
            }
            if let Some((ident, _)) = parse_ident(s) {
                args.push(ident.to_string());
            }
        };

        while let Some(ln) = self.current_line() {
            let mut broke_for_comment = false;
            let mut string_moved_line = false;

            while self.col < ln.len() {
                let start_line_before = self.line_idx;
                let rest = &ln[self.col..];
                let ch = rest.chars().next().unwrap();

                if ch == '#' {
                    broke_for_comment = true;
                    break;
                }
                if rest.starts_with("\"\"\"") {
                    self.skip_string(QuoteKind::TripleDouble);
                    prev_was_ident = false;
                    if self.line_idx != start_line_before {
                        string_moved_line = true;
                        break;
                    }
                    continue;
                }
                if rest.starts_with("'''") {
                    self.skip_string(QuoteKind::TripleSingle);
                    prev_was_ident = false;
                    if self.line_idx != start_line_before {
                        string_moved_line = true;
                        break;
                    }
                    continue;
                }
                if ch == '"' {
                    self.skip_string(QuoteKind::SingleDouble);
                    prev_was_ident = false;
                    if self.line_idx != start_line_before {
                        string_moved_line = true;
                        break;
                    }
                    continue;
                }
                if ch == '\'' {
                    self.skip_string(QuoteKind::SingleSingle);
                    prev_was_ident = false;
                    if self.line_idx != start_line_before {
                        string_moved_line = true;
                        break;
                    }
                    continue;
                }

                if depth == 0 {
                    if ch == ')' {
                        commit_param(&current, &mut args, &mut stop_collecting);
                        self.col += 1;
                        return args;
                    }
                    if ch == ',' && !in_lambda {
                        commit_param(&current, &mut args, &mut stop_collecting);
                        current.clear();
                        seen_colon_or_eq = false;
                        prev_was_ident = false;
                        self.col += 1;
                        continue;
                    }
                    if in_lambda && ch == ':' {
                        in_lambda = false;
                        prev_was_ident = false;
                        self.col += 1;
                        continue;
                    }
                    if !seen_colon_or_eq && (ch == ':' || ch == '=') {
                        seen_colon_or_eq = true;
                        prev_was_ident = false;
                        self.col += 1;
                        continue;
                    }
                    if seen_colon_or_eq
                        && !prev_was_ident
                        && rest.starts_with("lambda")
                        && !rest[6..].chars().next().is_some_and(is_ident_cont)
                    {
                        in_lambda = true;
                        prev_was_ident = true;
                        self.col += 6;
                        continue;
                    }
                    if matches!(ch, '(' | '[' | '{') {
                        depth += 1;
                        prev_was_ident = false;
                        self.col += 1;
                        continue;
                    }
                    if !seen_colon_or_eq && !stop_collecting {
                        current.push(ch);
                    }
                    prev_was_ident = is_ident_cont(ch);
                    self.col += ch.len_utf8();
                } else {
                    match ch {
                        '(' | '[' | '{' => depth += 1,
                        ')' | ']' | '}' => depth = depth.saturating_sub(1),
                        _ => {}
                    }
                    prev_was_ident = is_ident_cont(ch);
                    self.col += ch.len_utf8();
                }
            }

            if string_moved_line {
                continue;
            }
            if broke_for_comment || self.col >= ln.len() {
                if !seen_colon_or_eq && !stop_collecting {
                    current.push(' ');
                }
                prev_was_ident = false;
                if !self.advance_line() {
                    break;
                }
            }
        }

        commit_param(&current, &mut args, &mut stop_collecting);
        args
    }

    /// Scan from current position until `:` at bracket depth 0, returning `(line_idx, rest_after_colon)`.
    fn scan_to_header_colon(&mut self) -> Option<(usize, &'a str)> {
        let mut depth: usize = 0;

        while let Some(ln) = self.current_line() {
            let mut broke_for_comment = false;
            let mut string_moved_line = false;

            while self.col < ln.len() {
                let start_line_before = self.line_idx;
                let rest = &ln[self.col..];
                let ch = rest.chars().next().unwrap();

                if ch == '#' {
                    broke_for_comment = true;
                    break;
                }
                if rest.starts_with("\"\"\"") {
                    self.skip_string(QuoteKind::TripleDouble);
                    if self.line_idx != start_line_before {
                        string_moved_line = true;
                        break;
                    }
                    continue;
                }
                if rest.starts_with("'''") {
                    self.skip_string(QuoteKind::TripleSingle);
                    if self.line_idx != start_line_before {
                        string_moved_line = true;
                        break;
                    }
                    continue;
                }
                if ch == '"' {
                    self.skip_string(QuoteKind::SingleDouble);
                    if self.line_idx != start_line_before {
                        string_moved_line = true;
                        break;
                    }
                    continue;
                }
                if ch == '\'' {
                    self.skip_string(QuoteKind::SingleSingle);
                    if self.line_idx != start_line_before {
                        string_moved_line = true;
                        break;
                    }
                    continue;
                }

                if depth == 0 && ch == ':' {
                    let after = &ln[self.col + 1..];
                    return Some((self.line_idx, after));
                }
                match ch {
                    '(' | '[' | '{' => depth += 1,
                    ')' | ']' | '}' => depth = depth.saturating_sub(1),
                    _ => {}
                }
                self.col += ch.len_utf8();
            }

            if string_moved_line {
                continue;
            }
            if (broke_for_comment || self.col >= ln.len()) && !self.advance_line() {
                break;
            }
        }
        None
    }
}

fn match_symbol_start(line: &str) -> Option<(PySymbolKind, String, usize)> {
    let trimmed = line.trim_start_matches([' ', '\t']);
    let (kind, after_kw) = if let Some(rest) = strip_kw(trimmed, "def") {
        (PySymbolKind::Def, rest)
    } else if let Some(rest) = strip_kw(trimmed, "async").and_then(|r| strip_kw(r, "def")) {
        (PySymbolKind::Def, rest)
    } else {
        let rest = strip_kw(trimmed, "class")?;
        (PySymbolKind::Class, rest)
    };

    let (ident, after_ident) = parse_ident(after_kw)?;
    let next_non_ws = after_ident.trim_start_matches([' ', '\t']).chars().next();
    match kind {
        PySymbolKind::Def => {
            if !matches!(next_non_ws, Some('(' | '[' | '\\') | None) {
                return None;
            }
        }
        PySymbolKind::Class => {
            if !matches!(next_non_ws, Some(':' | '(' | '[' | '\\') | None) {
                return None;
            }
        }
    }

    let after_ident_col = line.len() - after_ident.len();
    Some((kind, ident.to_string(), after_ident_col))
}

fn compute_block_end(
    lex: &[LineLex],
    header_end_idx: usize,
    sym_indent: usize,
    rest_after_colon: &str,
) -> usize {
    if has_code_outside_comment(rest_after_colon) {
        // Single-line suite (e.g. `def f(): return 1`), extend across any multiline continuation
        let mut end_idx = header_end_idx;
        while end_idx + 1 < lex.len() && !lex[end_idx + 1].starts_logical_stmt {
            end_idx += 1;
        }
        return end_idx;
    }

    let mut cand_end = lex.len().saturating_sub(1);
    for (j, item) in lex.iter().enumerate().skip(header_end_idx + 1) {
        if item.starts_logical_stmt && !item.is_blank_or_comment && item.indent <= sym_indent {
            cand_end = j.saturating_sub(1);
            break;
        }
    }

    while cand_end > header_end_idx && lex[cand_end].is_blank_or_comment {
        cand_end -= 1;
    }
    cand_end
}

pub fn parse_python_outline(lines: &[&str]) -> PyOutline {
    if lines.is_empty() {
        return PyOutline {
            module_doc: None,
            top_items: Vec::new(),
            all_symbols: Vec::new(),
        };
    }

    let module_doc = extract_module_docstring(lines);
    let lex = scan_lines_lex(lines);
    let mut all_symbols: Vec<PySymbol> = Vec::new();

    for idx in 0..lines.len() {
        if !lex[idx].starts_logical_stmt || lex[idx].is_blank_or_comment {
            continue;
        }
        let line = line_clean(lines, idx);
        let Some((kind, name, after_name_col)) = match_symbol_start(line) else {
            continue;
        };

        let mut cursor = Cursor::new(lines, idx, after_name_col);
        let args = match kind {
            PySymbolKind::Def => cursor.parse_def_args(),
            PySymbolKind::Class => Vec::new(),
        };
        let Some((header_end_idx, rest_after_colon)) = cursor.scan_to_header_colon() else {
            continue;
        };
        let end_idx = compute_block_end(&lex, header_end_idx, lex[idx].indent, rest_after_colon);

        all_symbols.push(PySymbol {
            kind,
            name,
            args,
            start_line: idx + 1,
            header_end_line: header_end_idx + 1,
            end_line: end_idx + 1,
            indent: lex[idx].indent,
        });
    }

    let mut top_items = Vec::new();
    for sym in &all_symbols {
        if sym.indent != 0 {
            continue;
        }
        match sym.kind {
            PySymbolKind::Def => top_items.push(PyTopItem::Func(sym.clone())),
            PySymbolKind::Class => {
                // Find the direct child indentation level of this class body.
                let class_body_indent = lex
                    .iter()
                    .enumerate()
                    .take(sym.end_line)
                    .skip(sym.header_end_line)
                    .find(|(_, item)| {
                        item.starts_logical_stmt
                            && !item.is_blank_or_comment
                            && item.indent > sym.indent
                    })
                    .map(|(_, item)| item.indent);

                let methods = if let Some(body_indent) = class_body_indent {
                    all_symbols
                        .iter()
                        .filter(|sub| {
                            sub.kind == PySymbolKind::Def
                                && sub.start_line > sym.header_end_line
                                && sub.start_line <= sym.end_line
                                && sub.indent == body_indent
                        })
                        .cloned()
                        .collect()
                } else {
                    Vec::new()
                };

                top_items.push(PyTopItem::Class(PyClassEntry {
                    symbol: sym.clone(),
                    methods,
                }));
            }
        }
    }

    PyOutline {
        module_doc,
        top_items,
        all_symbols,
    }
}

/// Find a Python symbol (`def` / `async def` / `class`) matching `name`,
/// preferring shallowest indentation (BFS order matching Python `ast.walk`).
pub fn find_python_symbol(lines: &[&str], name: &str) -> Option<PySymbol> {
    let outline = parse_python_outline(lines);
    outline
        .all_symbols
        .into_iter()
        .filter(|sym| sym.name == name)
        .min_by_key(|sym| (sym.indent, sym.start_line))
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn test_docstring_and_triple_quote_immunity() {
        let src = r#"#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
한국어 모듈 설명 문서입니다.
def fake_inside_doc():
    pass
"""

def real_func(a: int, b: str = "def fake_in_str():") -> None:
    s = '''
def also_fake():
    pass
class FakeClass:
    pass
'''
    return None
"#;
        let lines: Vec<&str> = src.lines().collect();
        let outline = parse_python_outline(&lines);
        assert_eq!(
            outline.module_doc.as_deref(),
            Some("한국어 모듈 설명 문서입니다.")
        );
        assert_eq!(outline.top_items.len(), 1);
        match &outline.top_items[0] {
            PyTopItem::Func(f) => {
                assert_eq!(f.name, "real_func");
                assert_eq!(f.args, vec!["a", "b"]);
                assert_eq!(f.start_line, 9);
                assert_eq!(f.end_line, 16);
            }
            _ => panic!("expected func"),
        }
    }

    #[test]
    fn test_multiline_args_posonly_kwonly_and_decorators() {
        let src = r#"@decorator_one
@decorator_two(x=1)
async def complex_fn(
    pos_only: int,
    /,
    normal_a: dict[str, tuple[int, str]] = {"a:b": (1, "x,y")},
    # comment inside params
    normal_b: object = lambda u, v: (u, v),
    *args,
    kw_only: bool = True,
    **kwargs,
) -> tuple[
    int,
    str,
]:
    if kw_only:
        return (1, "한글")
    return (0, "")

# comment before next
class MyService(
    BaseA,
    BaseB,
):
    """Class docstring."""

    @staticmethod
    def helper(x: int) -> int:
        def inner_nested(z):
            return z + 1
        return inner_nested(x)

    def one_liner(self, val): return val * 2
"#;
        let lines: Vec<&str> = src.lines().collect();
        let outline = parse_python_outline(&lines);
        assert_eq!(outline.module_doc, None);
        assert_eq!(outline.top_items.len(), 2);

        match &outline.top_items[0] {
            PyTopItem::Func(f) => {
                assert_eq!(f.name, "complex_fn");
                assert_eq!(f.args, vec!["normal_a", "normal_b"]);
                assert_eq!(f.start_line, 3);
                assert_eq!(f.end_line, 18);
            }
            _ => panic!("expected complex_fn"),
        }

        match &outline.top_items[1] {
            PyTopItem::Class(c) => {
                assert_eq!(c.symbol.name, "MyService");
                assert_eq!(c.symbol.start_line, 21);
                assert_eq!(c.symbol.end_line, 33);
                assert_eq!(c.methods.len(), 2);
                assert_eq!(c.methods[0].name, "helper");
                assert_eq!(c.methods[0].args, vec!["x"]);
                assert_eq!(c.methods[0].start_line, 28);
                assert_eq!(c.methods[0].end_line, 31);
                assert_eq!(c.methods[1].name, "one_liner");
                assert_eq!(c.methods[1].args, vec!["self", "val"]);
                assert_eq!(c.methods[1].start_line, 33);
                assert_eq!(c.methods[1].end_line, 33);
            }
            _ => panic!("expected MyService"),
        }

        // tslice symbol lookup should find nested `inner_nested` as well
        let nested = find_python_symbol(&lines, "inner_nested").unwrap();
        assert_eq!(nested.start_line, 29);
        assert_eq!(nested.end_line, 30);
    }

    #[test]
    fn test_find_symbol_prefers_outer_scope_like_ast_walk() {
        let src = r#"class Outer:
    def run(self):
        return 1

def run():
    return 2
"#;
        let lines: Vec<&str> = src.lines().collect();
        let sym = find_python_symbol(&lines, "run").unwrap();
        assert_eq!(sym.start_line, 5);
        assert_eq!(sym.end_line, 6);
    }

    #[test]
    fn test_raw_docstring_and_multiline_bracket_end_lineno() {
        let src = concat!(
            "r\"\"\"raw\\path\\doc\"\"\"\n",
            "def build(x):\n",
            "    items = [\n",
            "\"zero_indent_inside_list\",\n",
            "    ]\n",
            "    # trailing comment inside block\n",
            "\n",
            "def after():\n",
            "    pass\n",
        );
        let lines: Vec<&str> = src.lines().collect();
        let outline = parse_python_outline(&lines);
        assert_eq!(outline.module_doc.as_deref(), Some(r"raw\path\doc"));
        assert_eq!(outline.top_items.len(), 2);
        match &outline.top_items[0] {
            PyTopItem::Func(f) => {
                assert_eq!(f.name, "build");
                assert_eq!(f.start_line, 2);
                assert_eq!(f.end_line, 5);
            }
            _ => panic!("expected build"),
        }
    }
}
