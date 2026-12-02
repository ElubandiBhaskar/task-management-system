// Quick checks run in the browser before anything is sent, so people get instant feedback.
// The server repeats every check; these only save a round trip.

export function validateRegistration(values) {
  const fields = {};
  if (!values.first_name.trim()) fields.first_name = 'Enter your first name.';
  if (!/^\S+@\S+\.\S+$/.test(values.email.trim())) fields.email = 'Enter a valid email address.';
  if (values.password.length < 8) fields.password = 'Use at least 8 characters.';
  if (values.password_confirm !== values.password) fields.password_confirm = 'Passwords do not match.';
  return fields;
}

export function validatePasswordChange(values) {
  const fields = {};
  if (!values.current_password) fields.current_password = 'Enter your current password.';
  if (values.new_password.length < 8) fields.new_password = 'Use at least 8 characters.';
  if (values.new_password_confirm !== values.new_password) fields.new_password_confirm = 'Passwords do not match.';
  return fields;
}

export function validateTask(values) {
  const fields = {};
  const title = values.title.trim();
  if (!title) fields.title = 'Give the task a title.';
  else if (title.length > 200) fields.title = 'Keep the title under 200 characters.';
  return fields;
}
