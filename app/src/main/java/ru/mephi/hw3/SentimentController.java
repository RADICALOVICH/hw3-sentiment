package ru.mephi.hw3;

import static java.time.temporal.ChronoUnit.MICROS;

import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import java.time.Duration;
import java.util.EnumMap;
import java.util.Map;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.server.ResponseStatusException;

@RestController
public class SentimentController {
    private final SentimentModel model;
    private final Timer inference;
    private final Map<SentimentModel.Label, Counter> predictions =
            new EnumMap<>(SentimentModel.Label.class);
    private final String pod;

    public SentimentController(SentimentModel model, MeterRegistry registry,
                               @Value("${POD_NAME:local}") String pod) {
        this.model = model;
        this.pod = pod;
        inference = Timer.builder("sentiment.inference")
                .description("Time spent in the classifier")
                .publishPercentileHistogram()
                .serviceLevelObjectives(
                        Duration.of(10, MICROS), Duration.of(25, MICROS),
                        Duration.of(50, MICROS), Duration.of(100, MICROS),
                        Duration.of(200, MICROS), Duration.of(300, MICROS),
                        Duration.of(500, MICROS), Duration.of(750, MICROS))
                .register(registry);
        for (SentimentModel.Label label : SentimentModel.Label.values()) {
            predictions.put(label, registry.counter("sentiment.predictions", "label", label.value()));
        }
    }

    @GetMapping("/api/sentiment")
    public ResponseEntity<Prediction> sentiment(@RequestParam String text) {
        if (text.length() > 2048 || text.isBlank()) {
            throw new ResponseStatusException(HttpStatus.BAD_REQUEST,
                    "text must contain 1 to 2048 characters and must not be blank");
        }

        SentimentModel.Label label = inference.record(() -> model.predict(text));
        predictions.get(label).increment();
        return ResponseEntity.ok().header("X-Served-By", pod)
                .body(new Prediction(label.value()));
    }

    public record Prediction(String sentiment) {}
}
