---
title: User Login
pages: [LoginPage, DashboardPage]
---

## User Story

As a staff member, I want to log into the system using my work credentials so that I can access my team's workflows.

## Acceptance Criteria

**Scenario 1: Successful login with valid credentials**
- Given I am on the login page
- When I enter a valid username and password
- And I click the Sign In button
- Then I should be redirected to the dashboard
- And the page title should contain "Dashboard"

**Scenario 2: Failed login with invalid credentials**
- Given I am on the login page
- When I enter an invalid username or wrong password
- And I click the Sign In button
- Then I should remain on the login page
- And I should see an error message indicating invalid credentials

**Scenario 3: Login page loads correctly**
- Given I navigate to the application URL
- Then the login page should be displayed
- And the username and password fields should be visible
- And the Sign In button should be present
