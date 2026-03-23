package com.yourcompany.base;

import org.openqa.selenium.JavascriptExecutor;
import org.openqa.selenium.OutputType;
import org.openqa.selenium.TakesScreenshot;
import org.openqa.selenium.WebDriver;
import org.testng.ITestListener;
import org.testng.ITestResult;

import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.Paths;

/**
 * TestNG listener — captures a screenshot after every test (pass or fail).
 *
 * Password fields are blanked via JS before the screenshot is taken so
 * credentials never appear in test evidence.
 *
 * Screenshots are written to:
 *   target/screenshots/{SimpleClassName}_{testMethodName}_{PASS|FAIL|ERROR}.png
 *
 * The analyst agent's report_generator.py reads this directory to embed
 * screenshots into the HTML evidence report.
 *
 * Registration: declared in src/test/resources/testng.xml
 */
public class ScreenshotListener implements ITestListener {

    private static final String SCREENSHOT_DIR = "target/screenshots";

    @Override
    public void onTestSuccess(ITestResult result) {
        capture(result, "PASS");
    }

    @Override
    public void onTestFailure(ITestResult result) {
        capture(result, "FAIL");
    }

    @Override
    public void onTestSkipped(ITestResult result) {
        // Skipped tests have no browser state — nothing to capture
    }

    // -----------------------------------------------------------------------

    private void capture(ITestResult result, String status) {
        WebDriver driver = resolveDriver(result);
        if (driver == null) {
            return;
        }

        try {
            maskPasswordFields(driver);
            byte[] bytes = ((TakesScreenshot) driver).getScreenshotAs(OutputType.BYTES);
            Path dir = Paths.get(SCREENSHOT_DIR);
            Files.createDirectories(dir);
            Path dest = dir.resolve(buildFilename(result, status));
            Files.write(dest, bytes);
        } catch (IOException e) {
            System.err.println("[ScreenshotListener] Could not save screenshot: " + e.getMessage());
        }
    }

    /**
     * Retrieve the WebDriver from the test instance.
     * Test classes must extend BaseTest which exposes the driver field.
     */
    private WebDriver resolveDriver(ITestResult result) {
        Object instance = result.getInstance();
        if (instance instanceof BaseTest) {
            return ((BaseTest) instance).driver;
        }
        return null;
    }

    /**
     * Blank all password inputs before taking the screenshot.
     * This is best-effort — a JS failure must never cause a test to fail.
     */
    private void maskPasswordFields(WebDriver driver) {
        try {
            ((JavascriptExecutor) driver).executeScript(
                "document.querySelectorAll('input[type=\"password\"]').forEach(function(el) {" +
                "  el.value = '';" +
                "  el.setAttribute('placeholder', '••••••••');" +
                "});"
            );
        } catch (Exception ignored) {
            // Best-effort masking — never fail the test
        }
    }

    private String buildFilename(ITestResult result, String status) {
        String className = result.getTestClass().getRealClass().getSimpleName();
        String method = result.getMethod().getMethodName();
        // Sanitise in case method names contain special characters
        String safe = (className + "_" + method).replaceAll("[^A-Za-z0-9_]", "_");
        return safe + "_" + status + ".png";
    }
}
