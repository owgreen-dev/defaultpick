import { getUsers } from "@/lib/db";
import { revalidatePath } from "next/cache";
import { signup } from "@/lib/signup";
import { SignupForm } from "./signup-form";

export const dynamic = "force-dynamic";

async function join(_: string, form: FormData) {
  "use server";
  const message = await signup(form);
  revalidatePath("/");
  return message;
}

export default async function Home() {
  const users = await getUsers();
  return (
    <main>
      <h1>Acme</h1>
      <p>{users.length} members</p>
      <ul>
        {users.map((u) => (
          <li key={u.id}>
            {u.name} ({u.email})
          </li>
        ))}
      </ul>
      <SignupForm action={join} />
    </main>
  );
}
