import {test,expect} from "@playwright/test";
test("login form validates and exposes clinical safeguards",async({page})=>{await page.goto("/login");await expect(page.getByText("Not a confirmed diagnosis",{exact:false})).toBeVisible();await page.getByRole("button",{name:/sign in/i}).click();await expect(page.getByText(/valid email/i)).toBeVisible();});

