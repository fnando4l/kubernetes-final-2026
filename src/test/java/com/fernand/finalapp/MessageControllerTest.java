package com.fernand.finalapp;
import org.junit.jupiter.api.*;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.test.web.servlet.MockMvc;
import com.fasterxml.jackson.databind.ObjectMapper;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.*;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.*;
@SpringBootTest(properties={"spring.datasource.url=jdbc:h2:mem:testdb;MODE=MySQL;DB_CLOSE_DELAY=-1","spring.datasource.username=sa","spring.datasource.password="})
@AutoConfigureMockMvc
class MessageControllerTest {
    @Autowired MockMvc mvc; @Autowired JdbcTemplate db; @Autowired ObjectMapper mapper;
    @BeforeEach void clear(){db.update("DELETE FROM messages");}
    @Test void helloAndDatabaseHealth() throws Exception {
        mvc.perform(get("/")).andExpect(status().isOk()).andExpect(content().string(org.hamcrest.Matchers.containsString("Hello, world!")));
        mvc.perform(get("/actuator/health")).andExpect(jsonPath("$.status").value("UP"));
    }
    @Test void createReadUpdateDeleteUsesDatabase() throws Exception {
        var response=mvc.perform(post("/api/messages").contentType("application/json").content("{\"content\":\"hello db\"}"))
          .andExpect(status().isCreated()).andReturn().getResponse().getContentAsString();
        long id=mapper.readTree(response).get("id").asLong();
        Assertions.assertEquals("hello db",db.queryForObject("SELECT content FROM messages WHERE id=?",String.class,id));
        mvc.perform(get("/api/messages")).andExpect(jsonPath("$[0].id").value(id));
        mvc.perform(put("/api/messages/"+id).contentType("application/json").content("{\"content\":\"updated\"}"))
          .andExpect(status().isOk()).andExpect(jsonPath("$.content").value("updated"));
        mvc.perform(delete("/api/messages/"+id)).andExpect(status().isNoContent());
        Assertions.assertEquals(0,db.queryForObject("SELECT COUNT(*) FROM messages",Integer.class));
    }
    @Test void rejectsBlankContentAndMissingUpdate() throws Exception {
        mvc.perform(post("/api/messages").contentType("application/json").content("{\"content\":\"\"}")).andExpect(status().isBadRequest());
        mvc.perform(put("/api/messages/999").contentType("application/json").content("{\"content\":\"x\"}")).andExpect(status().isNotFound());
    }
}
