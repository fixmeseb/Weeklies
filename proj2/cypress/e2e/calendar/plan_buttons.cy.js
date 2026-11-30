// The plan form's other buttons send it to their own routes, not to Generate Plan

describe("Clear these days and Order these days", () => {
  const day = new Date();
  day.setDate(day.getDate() + 2);
  const pad = (n) => String(n).padStart(2, "0");
  const date = `${day.getFullYear()}-${pad(day.getMonth() + 1)}-${pad(day.getDate())}`;

  beforeEach(() => {
    cy.seedDatabase();
    cy.loginAsUser("testuser@example.com", "password123");
    cy.request("POST", "/menu/generate", { start_date: date, number_of_days: 2 });
    cy.visit(`/?week=${date}`);
    cy.get("#start_date").clear().type(date);
    cy.get("#days").clear().type("2");
  });

  it("clears the chosen days, and does not plan them again", () => {
    cy.intercept("POST", "/menu/generate").as("generate");
    cy.get("#clearDaysBtn").click();
    cy.get("#planNotice").should("contain.text", "Cleared 6 meals");
    cy.get("@generate.all").should("have.length", 0);
  });

  it("orders the chosen days", () => {
    cy.intercept("POST", "/menu/generate").as("generate");
    cy.intercept("POST", "/menu/order-plan").as("order");
    cy.get("#orderDaysBtn").click();
    cy.wait("@order");
    cy.get("#planNotice").should("contain.text", "Ordered");
    cy.get("@generate.all").should("have.length", 0);
  });

  it("still generates with the spinner", () => {
    cy.intercept("POST", "/menu/generate").as("generate");
    cy.get("#replaceExisting").check();
    cy.get("#generateMenuBtn").click();
    cy.wait("@generate").its("request.headers.accept").should("eq", "application/json");
    cy.location("search").should("eq", `?week=${date}`);
  });
});
