import frontend.*;
import java.nio.file.*;
import java.util.*;

/** 迭代遍历，避免测试探针自身在长表达式上先耗尽调用栈。 */
public final class MidtermProbe {
    private static final Set<String> BINARY = Set.of("AddExp", "MulExp", "RelExp", "EqExp", "LAndExp", "LOrExp", "PowerExp", "LXorExp", "ShiftExp");
    private static final Set<String> INTERESTING = Set.of("Stmt", "ForStmt", "FuncDef", "FuncStmt", "MainFuncDef", "InitVal", "ConstInitVal", "ConditionalExp", "PowerExp", "LXorExp", "ShiftExp", "CaseStmt", "CaseLabel");
    private static String quote(String value) {
        StringBuilder out = new StringBuilder("\"");
        for (char c : value.toCharArray()) {
            switch (c) {
                case '"' -> out.append("\\\"");
                case '\\' -> out.append("\\\\");
                case '\n' -> out.append("\\n");
                case '\r' -> out.append("\\r");
                case '\t' -> out.append("\\t");
                default -> { if (c < 32) out.append(String.format("\\u%04x", (int)c)); else out.append(c); }
            }
        }
        return out.append('"').toString();
    }
    private static String strings(List<String> values) {
        return "[" + String.join(",", values.stream().map(MidtermProbe::quote).toList()) + "]";
    }
    private static String shape(SyntaxNode root) {
        StringBuilder out = new StringBuilder();
        Deque<Object> work = new ArrayDeque<>(); work.push(root);
        while (!work.isEmpty()) {
            Object next = work.pop();
            if (next instanceof String text) { out.append(text); continue; }
            SyntaxNode node = (SyntaxNode) next;
            if (node.token() != null) { if (!node.missing()) out.append(node.token().lexeme()); continue; }
            var c = node.children();
            if (c.size() == 1) { work.push(c.get(0)); continue; }
            boolean binary = BINARY.contains(node.kind()) && c.size() == 3 && c.get(1).token() != null;
            boolean ternary = node.kind().equals("ConditionalExp") && c.size() == 5;
            out.append(binary || ternary ? "(" : node.kind() + "[");
            work.push(binary || ternary ? ")" : "]");
            for (int i = c.size() - 1; i >= 0; i--) {
                work.push(c.get(i));
                if (!binary && !ternary && i > 0) work.push(",");
            }
        }
        return out.toString();
    }
    private static String facts(SyntaxNode root, LexResult lex) {
        Map<String, Integer> counts = new TreeMap<>(); List<String> nodes = new ArrayList<>();
        Deque<SyntaxNode> work = new ArrayDeque<>(); if (root != null) work.push(root);
        while (!work.isEmpty()) {
            SyntaxNode node = work.pop();
            if (node.token() != null) continue;
            counts.merge(node.kind(), 1, Integer::sum);
            if (INTERESTING.contains(node.kind())) {
                List<String> tokens = node.children().stream().filter(c -> c.token() != null && !c.missing()).map(c -> c.token().lexeme()).toList();
                List<String> kinds = node.children().stream().map(c -> c.token() == null ? c.kind() : c.token().type().categoryCode()).toList();
                nodes.add("{\"kind\":" + quote(node.kind()) + ",\"tokens\":" + strings(tokens) + ",\"children\":" + strings(kinds) + "}");
            }
            for (int i = node.children().size() - 1; i >= 0; i--) work.push(node.children().get(i));
        }
        List<String> countEntries = new ArrayList<>();
        counts.forEach((key, value) -> countEntries.add(quote(key) + ":" + value));
        List<String> values = new ArrayList<>();
        for (Token t : lex.tokens()) if (t.value() instanceof Number) values.add("{\"lexeme\":" + quote(t.lexeme()) + ",\"category\":" + quote(t.type().categoryCode()) + ",\"value\":" + quote(t.value().toString()) + "}");
        return "{\"counts\":{" + String.join(",", countEntries) + "},\"nodes\":[" + String.join(",", nodes) + "],\"values\":[" + String.join(",", values) + "]}";
    }
    public static void main(String[] args) throws Exception {
        Path input = Path.of(args[0]), output = Path.of(args[1]);
        boolean lexerOnly = args.length > 2 && args[2].equals("lexer");
        Files.createDirectories(output);
        try (var paths = Files.list(input)) {
            for (Path source : paths.filter(p -> p.toString().endsWith(".sy") || p.getFileName().toString().equals("testfile.txt")).sorted().toList()) {
                Path run = output.resolve(source.getFileName().toString().replaceFirst("\\.(sy|txt)$", ""));
                Files.createDirectories(run);
                try {
                    var lex = new Lexer(Files.readString(source)).scan();
                    Files.writeString(run.resolve("lexer.txt"), lex.tokens().isEmpty() ? "" : String.join("\n", lex.tokens().stream().map(Token::output).toList()) + "\n");
                    Files.writeString(run.resolve("facts.json"), facts(null, lex));
                    if (lexerOnly) {
                        Files.writeString(run.resolve("error.txt"), String.join("", lex.errors().stream().map(e -> e.output() + "\n").toList()));
                        continue;
                    }
                    var parsed = new Parser(lex).parse();
                    Files.writeString(run.resolve("error.txt"), String.join("", parsed.errors().stream().map(e -> e.output() + "\n").toList()));
                    StringBuilder rendered = new StringBuilder(); parsed.root().writeTo(rendered);
                    Files.writeString(run.resolve("parser.txt"), rendered.toString());
                    Files.writeString(run.resolve("shape.txt"), shape(parsed.root()));
                    Files.writeString(run.resolve("facts.json"), facts(parsed.root(), lex));
                } catch (Exception | StackOverflowError e) {
                    Files.writeString(run.resolve("exception.txt"), e.toString());
                }
            }
        }
    }
}
