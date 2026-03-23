package com.yourcompany.base;

import com.epam.healenium.SelfHealingDriver;
import io.github.bonigarcia.wdm.WebDriverManager;
import org.openqa.selenium.WebDriver;
import org.openqa.selenium.chrome.ChromeDriver;
import org.openqa.selenium.chrome.ChromeOptions;
import org.testng.annotations.AfterMethod;
import org.testng.annotations.BeforeMethod;

/**
 * Base class for all test classes.
 *
 * Provides:
 *   - Self-healing WebDriver via Healenium (SelfHealingDriver.create)
 *   - WebDriverManager for automatic chromedriver management
 *   - Headless mode controlled by -Dheadless=true (default true)
 *   - app.baseUrl, test.username, test.password from system properties
 *     (set via Maven -D flags or CI environment — never hardcoded)
 *
 * All generated test classes should extend this class.
 */
public abstract class BaseTest {

    protected SelfHealingDriver driver;

    protected static final String BASE_URL =
            System.getProperty("app.baseUrl", "https://your-app.example.com");

    // Credentials from system properties only — never log or print these
    protected static final String TEST_USERNAME =
            System.getProperty("test.username", "");
    protected static final String TEST_PASSWORD =
            System.getProperty("test.password", "");

    @BeforeMethod
    public void setUp() {
        WebDriverManager.chromedriver().setup();

        ChromeOptions options = new ChromeOptions();
        if (Boolean.parseBoolean(System.getProperty("headless", "true"))) {
            options.addArguments("--headless=new", "--no-sandbox", "--disable-dev-shm-usage");
        }
        options.addArguments("--window-size=1440,900");

        // Wrap with Healenium — heals broken locators automatically on failure
        WebDriver raw = new ChromeDriver(options);
        driver = SelfHealingDriver.create(raw);

        driver.manage().window().maximize();
        driver.get(BASE_URL);
    }

    @AfterMethod
    public void tearDown() {
        if (driver != null) {
            driver.quit();
        }
    }
}
