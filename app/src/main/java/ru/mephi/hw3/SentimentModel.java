package ru.mephi.hw3;

import java.io.BufferedReader;
import java.io.IOException;
import java.io.InputStreamReader;
import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.EnumMap;
import java.util.HashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.regex.Matcher;
import java.util.regex.Pattern;
import org.springframework.core.io.ClassPathResource;
import org.springframework.stereotype.Component;

@Component
final class SentimentModel {
    private static final Pattern WORD = Pattern.compile("[\\p{L}\\p{N}]+");
    private final Map<String, double[]> logLikelihoods;
    private final double[] logPriors = new double[Label.values().length];

    SentimentModel() throws IOException {
        var classes = new EnumMap<Label, TrainingCounts>(Label.class);
        for (Label label : Label.values()) {
            classes.put(label, new TrainingCounts());
        }
        var vocabulary = new HashMap<String, double[]>();
        int documents = 0;
        var corpus = new ClassPathResource("train.tsv");
        try (var reader = new BufferedReader(new InputStreamReader(
                corpus.getInputStream(), StandardCharsets.UTF_8))) {
            String line;
            while ((line = reader.readLine()) != null) {
                String[] row = line.split("\t", 2);
                TrainingCounts counts = classes.get(Label.valueOf(row[0]));
                counts.documents++;
                documents++;
                for (String feature : features(row[1])) {
                    counts.tokens++;
                    counts.features.merge(feature, 1, Integer::sum);
                    vocabulary.computeIfAbsent(feature, key -> new double[logPriors.length]);
                }
            }
        }

        for (Label label : Label.values()) {
            TrainingCounts counts = classes.get(label);
            if (counts.documents == 0) {
                throw new IllegalStateException("Missing training samples for " + label);
            }
            logPriors[label.ordinal()] = Math.log((double) counts.documents / documents);
            double denominator = counts.tokens + vocabulary.size();
            vocabulary.forEach((feature, probabilities) -> probabilities[label.ordinal()] =
                    Math.log((counts.features.getOrDefault(feature, 0) + 1) / denominator));
        }
        logLikelihoods = Map.copyOf(vocabulary);
    }

    Label predict(String text) {
        double[] scores = logPriors.clone();
        boolean known = false;
        for (String feature : features(text)) {
            double[] likelihoods = logLikelihoods.get(feature);
            if (likelihoods != null) {
                known = true;
                for (int index = 0; index < scores.length; index++) {
                    scores[index] += likelihoods[index];
                }
            }
        }

        if (!known) {
            return Label.NEUTRAL;
        }
        Label winner = Label.NEUTRAL;
        for (Label label : Label.values()) {
            if (scores[label.ordinal()] > scores[winner.ordinal()]) {
                winner = label;
            }
        }
        return winner;
    }

    private static List<String> features(String text) {
        Matcher matcher = WORD.matcher(text.toLowerCase(Locale.ROOT));
        var features = new ArrayList<String>();
        String previous = null;
        while (matcher.find()) {
            String word = matcher.group();
            features.add(word);
            if (previous != null) {
                features.add(previous + " " + word);
            }
            previous = word;
        }
        return features;
    }

    enum Label {
        POSITIVE, NEGATIVE, NEUTRAL;

        String value() {
            return name().toLowerCase(Locale.ROOT);
        }
    }

    private static final class TrainingCounts {
        private final Map<String, Integer> features = new HashMap<>();
        private int documents;
        private int tokens;
    }
}
