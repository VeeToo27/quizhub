# QuizHub (Vercel + Firebase)

## 1. Firebase Setup
1. Go to https://console.firebase.google.com → **Add project**.
2. **Build → Authentication → Get started → Email/Password → Enable.**
3. **Build → Firestore Database → Create database** (production mode).
4. Paste `firestore.rules` into **Firestore → Rules → Publish**.
5. **Project settings → Your apps → Web (`</>`)** → register app → copy the `firebaseConfig` object into `index.html`.

## 2. Deploy to Vercel
- **GitHub:** Push this folder to a GitHub repo → import at https://vercel.com/new → leave Build Command and Output Directory blank → **Deploy**.
- **CLI:**
  ```bash
  npm i -g vercel
  vercel --prod
  ```

## 3. Authorize Your Vercel Domain
In Firebase Console → **Authentication → Settings → Authorized domains** → **Add domain** → add your `your-app.vercel.app` domain.

## 4. Making a Teacher
Everyone who signs up defaults to `student`. Sign up on your live site, then in **Firestore → `users` → your document**, change `role` from `student` to `teacher` and refresh. A teacher sees **Load sample quizzes** on the Quizzes page.
