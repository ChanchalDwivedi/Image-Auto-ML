export type DemoClass = { name: string; description: string };
export type ContactFields = { name: string; email: string; subject: string; message: string };

export function validateGuestDemo(projectName: string, classes: readonly DemoClass[], selected: readonly string[]): string[] {
  const errors: string[] = [];
  if (projectName.trim().length < 3 || projectName.trim().length > 80) errors.push("Project name must be 3–80 characters.");
  if (classes.length < 2 || classes.length > 10) errors.push("Add between 2 and 10 classes.");
  const labels = new Set<string>();
  classes.forEach((entry, index) => {
    const name = entry.name.trim();
    const description = entry.description.trim();
    if (name.length < 2 || name.length > 50) errors.push(`Class ${index + 1} name must be 2–50 characters.`);
    if (description.length < 12 || description.length > 500) errors.push(`Class ${index + 1} description must be 12–500 characters.`);
    if (name) {
      const normalized = name.toLocaleLowerCase();
      if (labels.has(normalized)) errors.push("Class names must be different.");
      labels.add(normalized);
    }
  });
  if (selected.length === 0) errors.push("Select at least one architecture.");
  return errors;
}

export function validateContact(values: ContactFields): string[] {
  const errors: string[] = [];
  if (values.name.trim().length < 2 || values.name.trim().length > 100) errors.push("Name must be 2–100 characters.");
  if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(values.email.trim()) || values.email.length > 254) errors.push("Enter a valid email address.");
  if (values.subject.trim().length < 3 || values.subject.trim().length > 120) errors.push("Subject must be 3–120 characters.");
  if (values.message.trim().length < 10 || values.message.trim().length > 2000) errors.push("Message must be 10–2000 characters.");
  return errors;
}
