package com.fernand.finalapp;
import java.util.*;
import jakarta.validation.Valid;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.Size;
import org.springframework.http.*;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.jdbc.support.GeneratedKeyHolder;
import org.springframework.web.bind.annotation.*;
import org.springframework.web.server.ResponseStatusException;
import java.sql.Statement;
@RestController
public class MessageController {
    private final JdbcTemplate db;
    public MessageController(JdbcTemplate db) { this.db = db; }
    public record Message(long id, String content) {}
    public record Input(@NotBlank @Size(max=500) String content) {}
    @GetMapping(value="/", produces=MediaType.TEXT_PLAIN_VALUE)
    public String hello() { return "Hello, world! Fernand Gbodjo's Kubernetes final is running.\n"; }
    @GetMapping("/api/messages")
    public List<Message> list() {
        return db.query("SELECT id, content FROM messages ORDER BY id", (r,n) -> new Message(r.getLong("id"), r.getString("content")));
    }
    @PostMapping("/api/messages")
    public ResponseEntity<Message> create(@Valid @RequestBody Input input) {
        var keys = new GeneratedKeyHolder();
        db.update(c -> { var s=c.prepareStatement("INSERT INTO messages(content) VALUES (?)", Statement.RETURN_GENERATED_KEYS); s.setString(1,input.content()); return s; },keys);
        return ResponseEntity.status(201).body(new Message(Objects.requireNonNull(keys.getKey()).longValue(),input.content()));
    }
    @PutMapping("/api/messages/{id}")
    public Message update(@PathVariable long id, @Valid @RequestBody Input input) {
        if(db.update("UPDATE messages SET content=? WHERE id=?",input.content(),id)==0) throw new ResponseStatusException(HttpStatus.NOT_FOUND);
        return new Message(id,input.content());
    }
    @DeleteMapping("/api/messages/{id}")
    @ResponseStatus(HttpStatus.NO_CONTENT)
    public void delete(@PathVariable long id) {
        if(db.update("DELETE FROM messages WHERE id=?",id)==0) throw new ResponseStatusException(HttpStatus.NOT_FOUND);
    }
}
