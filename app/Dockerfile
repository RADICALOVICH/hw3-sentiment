FROM eclipse-temurin:21-jdk-alpine AS runtime
RUN jlink --add-modules java.base,java.desktop,java.instrument,java.logging,java.management,java.naming,java.net.http,java.security.jgss,java.sql,java.xml,jdk.crypto.ec,jdk.management,jdk.unsupported \
    --strip-debug --no-header-files --no-man-pages --compress=zip-6 --output /opt/jre

FROM alpine:3.23
RUN apk add --no-cache libstdc++
COPY --from=runtime /opt/jre /opt/jre
WORKDIR /app
COPY target/sentiment-1.0.0.jar app.jar
USER 10001:10001
EXPOSE 8080 9091
ENTRYPOINT ["/opt/jre/bin/java", "-XX:MaxRAMPercentage=65", "-jar", "/app/app.jar"]
