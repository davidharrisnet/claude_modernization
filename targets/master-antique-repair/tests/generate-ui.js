// Generates targets/master-antique-repair/tests/ui/*.json (run from the tests folder).
const fs = require("fs");
const login = (u, p, capture = true) => [
  { goto: "/Account/Login", capture: false },
  { fill: "#MainContent_UserName", value: u },
  { fill: "#MainContent_Password", value: p },
  { click: "input[type=submit][value='Log in']", capture },
];
const logoff = { click: "a:text-is('Log off')" };
const write = (name, covers, steps) =>
  fs.writeFileSync(`ui/${name}.json`, JSON.stringify({ name, layer: "ui", covers, steps }, null, 2) + "\n");

write("u01-login-roles", ["Login.LogIn", "R-LoginLanding", "Site.Logout", "Default.Load", "AuthService.Login", "R-AuditLog"], [
  ...login("manager", "ManagerPass123!"), { goto: "/" }, logoff,
  ...login("employee1", "EmployeePass111!"), { goto: "/" }, logoff,
  ...login("customer1", "CustomerPass111!"), { goto: "/" }, logoff,
]);

write("u02-login-errors", ["Login.LogIn", "R-Lockout", "Login validators"], [
  { goto: "/Account/Login" },
  { click: "input[type=submit][value='Log in']" },
  { fill: "#MainContent_UserName", value: "customer2" },
  { click: "input[type=submit][value='Log in']" },
  { fill: "#MainContent_Password", value: "wrong-password" },
  { click: "input[type=submit][value='Log in']" },
  { fill: "#MainContent_UserName", value: "nobody-here" },
  { fill: "#MainContent_Password", value: "whatever1!" },
  { click: "input[type=submit][value='Log in']" },
  ...[1, 2, 3, 4].flatMap(() => [
    { fill: "#MainContent_UserName", value: "customer2" },
    { fill: "#MainContent_Password", value: "wrong-password" },
    { click: "input[type=submit][value='Log in']" },
  ]),
  { fill: "#MainContent_UserName", value: "customer2" },
  { fill: "#MainContent_Password", value: "CustomerPass222!" },
  { click: "input[type=submit][value='Log in']" },
]);

write("u03-login-returnurl", ["Login.LogIn", "R-ReturnUrl", "Login.Page_Load"], [
  { goto: "/Account/Login?ReturnUrl=%2FAuditLogView" },
  { fill: "#MainContent_UserName", value: "manager" },
  { fill: "#MainContent_Password", value: "ManagerPass123!" },
  { click: "input[type=submit][value='Log in']" },
  { newContext: true },
  { goto: "/Account/Login?ReturnUrl=http%3A%2F%2Fexample.com%2F" },
  { fill: "#MainContent_UserName", value: "customer1" },
  { fill: "#MainContent_Password", value: "CustomerPass111!" },
  { click: "input[type=submit][value='Log in']" },
  { newContext: true },
  { goto: "/Account/Login?ReturnUrl=%2FMetrics" },
  { click: "a:text-is('Sign up')" },
]);

write("u04-signup", ["SignUp.SignUp_Click", "R-PasswordPolicy", "R-ActiveUsername", "SignUp validators", "AuthService.SignUp", "R-AuditLog"], [
  { goto: "/Account/CustomerSignUp" },
  { click: "input[type=submit][value='Sign Up']" },
  { fill: "#MainContent_UserName", value: "newcustomer" },
  { fill: "#MainContent_Password", value: "Antique#2026" },
  { fill: "#MainContent_ConfirmPassword", value: "Antique#2027" },
  { click: "input[type=submit][value='Sign Up']" },
  { fill: "#MainContent_Password", value: "weak" },
  { fill: "#MainContent_ConfirmPassword", value: "weak" },
  { click: "input[type=submit][value='Sign Up']" },
  { fill: "#MainContent_UserName", value: "customer1" },
  { fill: "#MainContent_Password", value: "Antique#2026" },
  { fill: "#MainContent_ConfirmPassword", value: "Antique#2026" },
  { click: "input[type=submit][value='Sign Up']" },
  { fill: "#MainContent_UserName", value: "newcustomer" },
  { fill: "#MainContent_Password", value: "Antique#2026" },
  { fill: "#MainContent_ConfirmPassword", value: "Antique#2026" },
  { click: "input[type=submit][value='Sign Up']" },
  { goto: "/" },
  logoff,
  ...login("newcustomer", "Antique#2026"),
]);

write("u05-forgot-reset", ["ForgotPassword.Submit_Click", "ResetPassword.Page_Load", "ResetPassword.ResetPassword_Click", "R-ResetToken", "AuthService.RequestPasswordReset", "AuthService.ResetPassword", "R-AuditLog"], [
  { goto: "/Account/ForgotPassword" },
  { click: "input[type=submit][value='Request reset link']" },
  { fill: "#MainContent_UserName", value: "nobody-here" },
  { click: "input[type=submit][value='Request reset link']" },
  { fill: "#MainContent_UserName", value: "customer3" },
  { click: "input[type=submit][value='Request reset link']" },
  { click: "#MainContent_ResetLinkHyperLink" },
  { fill: "#MainContent_NewPassword", value: "Renewed#2026" },
  { fill: "#MainContent_ConfirmPassword", value: "Renewed#2027" },
  { click: "input[type=submit][value='Reset password']" },
  { fill: "#MainContent_NewPassword", value: "weak" },
  { fill: "#MainContent_ConfirmPassword", value: "weak" },
  { click: "input[type=submit][value='Reset password']" },
  { regoto: true },
  { fill: "#MainContent_NewPassword", value: "Renewed#2026" },
  { fill: "#MainContent_ConfirmPassword", value: "Renewed#2026" },
  { click: "input[type=submit][value='Reset password']" },
  { regoto: true },
  { goto: "/Account/Login" },
  { fill: "#MainContent_UserName", value: "customer3" },
  { fill: "#MainContent_Password", value: "CustomerPass333!" },
  { click: "input[type=submit][value='Log in']" },
  { fill: "#MainContent_UserName", value: "customer3" },
  { fill: "#MainContent_Password", value: "Renewed#2026" },
  { click: "input[type=submit][value='Log in']" },
  { newContext: true },
  { goto: "/Account/ResetPassword?userId=7&code=not-a-real-token" },
  { goto: "/Account/ResetPassword?userId=abc" },
]);

write("u06-lockout-cleared-by-reset", ["R-Lockout", "R-ResetToken", "AuthService.ResetPassword"], [
  ...[1, 2, 3, 4, 5].flatMap(() => [
    { goto: "/Account/Login", capture: false },
    { fill: "#MainContent_UserName", value: "customer4" },
    { fill: "#MainContent_Password", value: "wrong-password" },
    { click: "input[type=submit][value='Log in']", capture: false },
  ]),
  ...login("customer4", "CustomerPass444!"),
  { goto: "/Account/ForgotPassword" },
  { fill: "#MainContent_UserName", value: "customer4" },
  { click: "input[type=submit][value='Request reset link']" },
  { click: "#MainContent_ResetLinkHyperLink" },
  { fill: "#MainContent_NewPassword", value: "Unlocked#2026" },
  { fill: "#MainContent_ConfirmPassword", value: "Unlocked#2026" },
  { click: "input[type=submit][value='Reset password']" },
  ...login("customer4", "Unlocked#2026"),
]);

const long = "x".repeat(2001);
write("u07-submit-repair", ["SubmitRepair.Submit_Click", "R-DescriptionRules", "CustomerView.Page_Load"], [
  ...login("customer1", "CustomerPass111!"),
  { click: "a:text-is('Submit a new repair request')" },
  { click: "input[type=submit][value='Submit']" },
  { fill: "#MainContent_Description", value: "    " },
  { click: "input[type=submit][value='Submit']" },
  { fill: "#MainContent_Description", value: long },
  { click: "input[type=submit][value='Submit']" },
  { fill: "#MainContent_Description", value: "Inlay\u0007chipped" },
  { click: "input[type=submit][value='Submit']" },
  { fill: "#MainContent_Description", value: "  Edwardian bookcase - one glass pane is cracked.  " },
  { click: "input[type=submit][value='Submit']" },
]);

write("u08-customer-comments", ["CustomerView.PostComment_Click", "R-CommentRules", "CustomerView.MyTicketsGrid_RowDataBound"], [
  ...login("customer1", "CustomerPass111!"),
  { click: "#MainContent_MyTicketsGrid tr:has(> td:text-is('1')) button:has-text('Add Comment')", capture: false },
  { fill: "#MainContent_NewCommentText", value: "  Thank you - it looks wonderful.  " },
  { click: "#MainContent_PostCommentButton" },
  { click: "#MainContent_MyTicketsGrid tr:has(> td:text-is('1')) button:has-text('Add Comment')", capture: false },
  { click: "#MainContent_PostCommentButton" },
]);

write("u09-employee-work", ["EmployeeView.UnassignedGrid_RowCommand", "EmployeeView.ConfirmComplete_Click", "EmployeeView.PostComment_Click", "R-AssignOnlyUnassigned", "R-CompleteOnlyOwn", "R-CommentRules"], [
  ...login("employee1", "EmployeePass111!"),
  { click: "#MainContent_UnassignedGrid tr:has(> td:text-is('3')) input[value='Assign to Me']" },
  { click: "#MainContent_MyTicketsGrid tr:has(> td:text-is('2')) button:has-text('Mark Complete')", capture: false },
  { fill: "#MainContent_ModalCommentBox", value: "Re-glued the joint and clamped overnight." },
  { click: "#MainContent_ConfirmCompleteButton" },
  { click: "#MainContent_MyTicketsGrid tr:has(> td:text-is('3')) button:has-text('Mark Complete')", capture: false },
  { click: "#MainContent_ConfirmCompleteButton" },
  { click: "#MainContent_MyTicketsGrid tr:has(> td:text-is('1')) button:has-text('Add Comment')", capture: false },
  { fill: "#MainContent_NewCommentText", value: "Follow-up: re-waxed the top." },
  { click: "#MainContent_PostCommentButton" },
  { click: "#MainContent_MyTicketsGrid tr:has(> td:text-is('1')) button:has-text('Add Comment')", capture: false },
  { click: "#MainContent_PostCommentButton" },
]);

write("u10-manager-employees", ["ManagerView.AddEmployee_Click", "ManagerView.EditEmployeeDropDown_SelectedIndexChanged", "ManagerView.SaveEmployee_Click", "ManagerView.DeleteEmployee_Click", "ManagerView.ViewEmployeeDropDown_SelectedIndexChanged", "R-PasswordPolicy", "R-ActiveUsername", "R-SoftDelete"], [
  ...login("manager", "ManagerPass123!"),
  { click: "button[data-target='#employeeManagementBody']" },
  { fill: "#MainContent_NewEmployeeUserName", value: "employee4" },
  { fill: "#MainContent_NewEmployeePassword", value: "Workshop#2026" },
  { fill: "#MainContent_NewEmployeeConfirmPassword", value: "Workshop#2026" },
  { click: "input[type=submit][value='Add Employee']" },
  { fill: "#MainContent_NewEmployeeUserName", value: "employee1" },
  { fill: "#MainContent_NewEmployeePassword", value: "Workshop#2026" },
  { fill: "#MainContent_NewEmployeeConfirmPassword", value: "Workshop#2026" },
  { click: "input[type=submit][value='Add Employee']" },
  { fill: "#MainContent_NewEmployeeUserName", value: "employee5" },
  { fill: "#MainContent_NewEmployeePassword", value: "Workshop#2026" },
  { fill: "#MainContent_NewEmployeeConfirmPassword", value: "Workshop#2027" },
  { click: "input[type=submit][value='Add Employee']" },
  { click: "input[type=submit][value='Save Changes'] >> nth=0" },
  { select: "#MainContent_EditEmployeeDropDown", value: "3" },
  { fill: "#MainContent_EditEmployeeUserName", value: "employee2b" },
  { click: "input[type=submit][value='Save Changes'] >> nth=0" },
  { fill: "#MainContent_EditEmployeeNewPassword", value: "short" },
  { fill: "#MainContent_EditEmployeeConfirmPassword", value: "short" },
  { click: "input[type=submit][value='Save Changes'] >> nth=0" },
  { select: "#MainContent_EditEmployeeDropDown", value: "4" },
  { click: "input[type=submit][value='Delete Employee']" },
  { select: "#MainContent_EditEmployeeDropDown", value: "" },
  { select: "#MainContent_ViewEmployeeDropDown", value: "2" },
  { select: "#MainContent_ViewEmployeeDropDown", value: "5" },
  { select: "#MainContent_ViewEmployeeDropDown", value: "" },
  { goto: "/ManagerView" },
  logoff,
  ...login("employee3", "EmployeePass333!"),
  ...login("employee2b", "EmployeePass222!"),
]);

write("u11-manager-customers", ["ManagerView.AddCustomer_Click", "ManagerView.EditCustomerDropDown_SelectedIndexChanged", "ManagerView.SaveCustomer_Click", "ManagerView.DeleteCustomer_Click", "R-DeletedCannotLogin", "R-ActiveUsername"], [
  ...login("manager", "ManagerPass123!"),
  { click: "button[data-target='#customerManagementBody']" },
  { fill: "#MainContent_NewCustomerUserName", value: "customer9" },
  { fill: "#MainContent_NewCustomerPassword", value: "Antique#2026" },
  { fill: "#MainContent_NewCustomerConfirmPassword", value: "Antique#2026" },
  { click: "input[type=submit][value='Add Customer']" },
  { fill: "#MainContent_NewCustomerUserName", value: "customer2" },
  { fill: "#MainContent_NewCustomerPassword", value: "Antique#2026" },
  { fill: "#MainContent_NewCustomerConfirmPassword", value: "Antique#2026" },
  { click: "input[type=submit][value='Add Customer']" },
  { select: "#MainContent_EditCustomerDropDown", value: "6" },
  { fill: "#MainContent_EditCustomerUserName", value: "customer2x" },
  { fill: "#MainContent_EditCustomerNewPassword", value: "Antique#2027" },
  { fill: "#MainContent_EditCustomerConfirmPassword", value: "Antique#2027" },
  { click: "input[type=submit][value='Save Changes'] >> nth=1" },
  { select: "#MainContent_EditCustomerDropDown", value: "12" },
  { click: "input[type=submit][value='Delete Customer']" },
  { click: "input[type=submit][value='Delete Customer']" },
  { fill: "#MainContent_NewCustomerUserName", value: "customer8" },
  { fill: "#MainContent_NewCustomerPassword", value: "Antique#2026" },
  { fill: "#MainContent_NewCustomerConfirmPassword", value: "Antique#2026" },
  { click: "input[type=submit][value='Add Customer']" },
  { newContext: true },
  ...login("customer2", "CustomerPass222!"),
  ...login("customer2x", "Antique#2027"),
  { newContext: true },
  ...login("customer8", "Antique#2026"),
]);

write("u12-audit-log", ["AuditLogView.Page_Load", "AuditLogView.AuditLogGrid_PageIndexChanging", "AuditLogView.PageSizeList_SelectedIndexChanged", "AuditLogView.Search_Click", "AuditLogView.ClearSearch_Click", "AuditLogView.AuditLogGrid_RowDataBound"], [
  ...login("manager", "ManagerPass123!", false),
  { goto: "/AuditLogView" },
  { click: "#MainContent_AuditLogGrid a:text-is('2')" },
  { click: "#MainContent_AuditLogGrid a:text-is('Last')" },
  { select: "#MainContent_PageSizeList", value: "20" },
  { click: "#MainContent_AuditLogGrid a:text-is('3')" },
  { fill: "#MainContent_EntityIdSearchText", value: "4" },
  { click: "input[type=submit][value='Search']" },
  { fill: "#MainContent_EntityIdSearchText", value: "abc" },
  { click: "input[type=submit][value='Search']" },
  { click: "input[type=submit][value='Clear']" },
  { click: "#MainContent_AuditLogGrid a:text-is('View') >> nth=0" },
]);

write("u13-search", ["TicketDetailView.Page_Load", "TicketDetailView.TicketIdDropDown_SelectedIndexChanged", "TicketDetailView.Search_Click", "TicketDetailView.CustomerIdDropDown_SelectedIndexChanged", "TicketDetailView.CustomerSearch_Click", "TicketDetailView.EmployeeIdDropDown_SelectedIndexChanged", "TicketDetailView.EmployeeSearch_Click", "TicketDetailView.CommentSearch_Click", "R-SearchIncludesDeleted"], [
  ...login("manager", "ManagerPass123!", false),
  { goto: "/TicketDetailView" },
  { select: "#MainContent_TicketIdDropDown", value: "4" },
  { fill: "#MainContent_TicketIdText", value: "999" },
  { click: "#TicketSearchPane input[type=submit][value='Search']" },
  { fill: "#MainContent_TicketIdText", value: "abc" },
  { click: "#TicketSearchPane input[type=submit][value='Search']" },
  { fill: "#MainContent_TicketIdText", value: "7" },
  { click: "#TicketSearchPane input[type=submit][value='Search']" },
  { click: "a[href='#CustomerSearchPane']" },
  { select: "#MainContent_CustomerIdDropDown", value: "6" },
  { fill: "#MainContent_CustomerIdText", value: "2" },
  { click: "#CustomerSearchPane input[type=submit][value='Search']" },
  { click: "a[href='#EmployeeSearchPane']" },
  { fill: "#MainContent_EmployeeIdText", value: "3" },
  { click: "#EmployeeSearchPane input[type=submit][value='Search']" },
  { select: "#MainContent_EmployeeIdDropDown", value: "2" },
  { click: "a[href='#CommentSearchPane']" },
  { click: "#CommentSearchPane input[type=submit][value='Search']" },
  { fill: "#MainContent_CommentSearchText", value: "oak" },
  { click: "#CommentSearchPane input[type=submit][value='Search']" },
  { fill: "#MainContent_CommentSearchText", value: "zzz-no-match" },
  { click: "#CommentSearchPane input[type=submit][value='Search']" },
  { goto: "/TicketDetailView?id=7" },
  { click: "#TicketSearchPane dd a >> nth=0" },
  { goto: "/TicketDetailView?employeeId=4" },
  { goto: "/TicketDetailView?customerId=999" },
]);

write("u14-metrics", ["Metrics.Page_Load", "R-MetricsWindow"], [
  ...login("manager", "ManagerPass123!", false),
  { goto: "/Metrics" },
]);

write("u15-ip-throttle", ["R-IpThrottle", "AuthService.Login"], [
  { goto: "/Account/Login" },
  ...Array.from({ length: 20 }, (_, i) => [
    { fill: "#MainContent_UserName", value: "intruder" + i },
    { fill: "#MainContent_Password", value: "guess-" + i },
    { click: "input[type=submit][value='Log in']", capture: i >= 18 },
  ]).flat(),
  { fill: "#MainContent_UserName", value: "manager" },
  { fill: "#MainContent_Password", value: "ManagerPass123!" },
  { click: "input[type=submit][value='Log in']" },
  { goto: "/Account/ForgotPassword" },
  { fill: "#MainContent_UserName", value: "manager" },
  { click: "input[type=submit][value='Request reset link']" },
]);

console.log(fs.readdirSync("ui").join("\n"));
