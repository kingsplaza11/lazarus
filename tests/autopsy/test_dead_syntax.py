from hypothesis import given
from hypothesis import strategies as st

from autopsy.parsers.dead_syntax import find_dead_syntax, mask_non_code


def syntaxes(text):
    return [(f["line"], f["text"]) for f in find_dead_syntax(text)]


def test_finds_curly_offsets_like_taskfreak():
    src = "<?php\nfunction f($str) {\n    if ($str{0} == '_') {\n        return $str{strlen($str)-1};\n    }\n}\n"
    assert syntaxes(src) == [(3, "$str{0}"), (4, "$str{strlen($str)-1}")]


def test_finds_offsets_on_properties_and_array_elements():
    src = "<?php $c = $this->name{0} . $row['title']{1} . self::$prefix{2};"
    assert [t for _, t in syntaxes(src)] == ["$this->name{0}", "$row['title']{1}", "$prefix{2}"]


def test_ignores_blocks_and_modern_syntax():
    src = (
        "<?php\nif ($a) {\n}\nforeach ($items as $item) {\n}\nfunction g($x){ return $x[0]; }\n"
        "$s = \"{$name} and ${other}\";\n$f = function () use ($y) {};\n"
    )
    assert syntaxes(src) == []


def test_ignores_strings_comments_heredocs_and_html():
    src = (
        "<p>$price{0} in HTML</p>\n"
        "<?php\n"
        "$a = '$x{0}';\n"
        "$b = \"escaped \\\" $y{0}\";\n"
        "// $z{0}\n"
        "# $w{0}\n"
        "/* $v{0}\n   $u{0} */\n"
        "$h = <<<EOT\n$t{0}\nEOT;\n"
        "?>\n<span>$q{0}</span>\n"
    )
    assert syntaxes(src) == []


def test_code_after_heredoc_and_close_tag_is_still_scanned():
    src = "<?php $h = <<<'TXT'\nraw\nTXT;\n$k{0}; ?>\n<b>x</b>\n<?= $m{1} ?>"
    assert syntaxes(src) == [(4, "$k{0}"), (6, "$m{1}")]


def test_reports_why_and_version():
    found = find_dead_syntax("<?php echo $s{0};")
    assert found[0]["syntax"] == "{} string offsets"
    assert "PHP 8.0" in found[0]["why"]


@given(st.text(max_size=300))
def test_mask_keeps_length_and_newlines(text):
    masked = mask_non_code(text)
    assert len(masked) == len(text)
    assert [i for i, c in enumerate(masked) if c == "\n"] == [i for i, c in enumerate(text) if c == "\n"]


@given(st.text(max_size=300))
def test_never_crashes(text):
    for item in find_dead_syntax(text):
        assert item["line"] >= 1
