// Animate-dialog option groups. Each choice adds its sentence to the video prompt.
// First choice in each group is the default. Empty sentence = add nothing.
const PROMPT_OPTIONS = [
  {
    key: 'camera',
    label: 'Camera move',
    choices: [
      ['Static', 'The camera is locked off on a tripod and does not move.'],
      ['Push-in', 'The camera slowly pushes in toward the subject.'],
      ['Pull-back', 'The camera slowly pulls back, revealing more of the scene.'],
      ['Pan', 'The camera pans smoothly from left to right, following the action.'],
      ['Orbit', 'The camera slowly orbits around the subject in a smooth arc.'],
      ['Tracking', 'The camera tracks alongside the subject, keeping them in frame as they move.'],
      ['Handheld', 'Handheld camera with subtle natural shake, as if filmed by a person.'],
      ['Crane up', 'The camera rises smoothly upward like a crane shot.'],
    ],
  },
  {
    key: 'shot',
    label: 'Shot size',
    choices: [
      ['Medium', 'Medium shot framing the subject from the waist up.'],
      ['Close-up', 'Close-up shot focused on the face and expression.'],
      ['Full body', 'Full-body shot showing the subject head to toe.'],
      ['Wide', 'Wide shot showing the subject within the full environment.'],
    ],
  },
  {
    key: 'lens',
    label: 'Lens',
    choices: [
      ['50mm', 'Shot on a 50mm lens with natural perspective.'],
      ['35mm', 'Shot on a 35mm lens with a slightly wider, immersive view.'],
      ['85mm bokeh', 'Shot on an 85mm lens with shallow depth of field and a softly blurred background.'],
      ['Wide-angle', 'Shot on a wide-angle lens with dramatic perspective.'],
    ],
  },
  {
    key: 'light',
    label: 'Lighting',
    choices: [
      ['Keep image', 'Lighting matches the original image.'],
      ['Soft studio', 'Soft, even studio lighting with gentle shadows.'],
      ['Golden hour', 'Warm golden-hour sunlight with long soft shadows.'],
      ['Neon night', 'Night scene lit by colorful neon lights with reflections.'],
      ['Dramatic', 'Dramatic high-contrast lighting with deep shadows.'],
    ],
  },
  {
    key: 'energy',
    label: 'Motion energy',
    choices: [
      ['Natural', 'Movements are natural and fluid at a realistic pace.'],
      ['Subtle', 'Movements are subtle and slow, calm and gentle.'],
      ['Energetic', 'Movements are energetic, dynamic and expressive.'],
    ],
  },
  {
    key: 'style',
    label: 'Style',
    choices: [
      ['Cinematic', 'Cinematic look, film-like color grading, high detail.'],
      ['Commercial', 'Polished commercial advertisement look, clean and vibrant.'],
      ['Music video', 'Stylish music video aesthetic with bold mood.'],
      ['Phone / UGC', 'Casual smartphone footage look, authentic social media style.'],
      ['Documentary', 'Natural documentary look, realistic and unstaged.'],
    ],
  },
  {
    key: 'audio',
    label: 'Audio',
    choices: [
      ['Ambience', 'Audio: natural ambient sound matching the scene.'],
      ['Upbeat music', 'Audio: upbeat background music matching the movement.'],
      ['No music', 'Audio: quiet natural sounds only, no music.'],
    ],
  },
];

// Always appended: keeps the person/product looking like the source image.
const IDENTITY_SENTENCE =
  "The subject's face, body, clothing and details stay exactly the same as in the starting image.";
