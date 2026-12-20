const modelList = document.getElementById('model-list');
const newModelBtn = document.getElementById('new-model-btn');
const newModelDialog = document.getElementById('new-model-dialog');
const newModelForm = document.getElementById('new-model-form');
const cancelNewModel = document.getElementById('cancel-new-model');
const emptyState = document.getElementById('empty-state');
const modelView = document.getElementById('model-view');
const modelNameEl = document.getElementById('model-name');
const referenceImg = document.getElementById('reference-img');
const gallery = document.getElementById('gallery');
const generateForm = document.getElementById('generate-form');
const promptInput = document.getElementById('prompt-input');
const statusEl = document.getElementById('status');
const modeSelect = document.getElementById('mode-select');

let currentSlug = null;

async function loadModels() {
  const models = await fetch('/models').then((r) => r.json());
  modelList.innerHTML = '';
  for (const m of models) {
    const li = document.createElement('li');
    li.textContent = m.name;
    li.className = m.slug === currentSlug ? 'active' : '';
    li.addEventListener('click', () => selectModel(m.slug));
    modelList.appendChild(li);
  }
}

async function selectModel(slug) {
  currentSlug = slug;
  const model = await fetch(`/models/${slug}`).then((r) => r.json());
  emptyState.hidden = true;
  modelView.hidden = false;
  modelNameEl.textContent = model.name;
  referenceImg.src = `/data/models/${slug}/reference.png?t=${Date.now()}`;
  gallery.innerHTML = '';
  for (const filename of model.generations) {
    addGalleryImage(slug, filename);
  }
  loadModels();
}

function addGalleryImage(slug, filename) {
  const isVideo = filename.endsWith('.mp4');
  const card = document.createElement('div');
  card.className = 'card';
  const el = document.createElement(isVideo ? 'video' : 'img');
  el.src = `/data/models/${slug}/generations/${filename}`;
  card.appendChild(el);
  if (isVideo) {
    el.controls = true;
    el.loop = true;
  } else {
    card.appendChild(button('Animate', () => animate(filename)));
    card.appendChild(button('Use as reference', () => setReference(filename)));
  }
  gallery.appendChild(card);
}

function button(label, onClick) {
  const b = document.createElement('button');
  b.type = 'button';
  b.textContent = label;
  b.addEventListener('click', onClick);
  return b;
}

// POST JSON; shows errors in the status line. Returns parsed body or null.
async function postJson(url, body, pendingText) {
  statusEl.textContent = pendingText;
  const resp = await fetch(url, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(body),
  });
  if (!resp.ok) {
    statusEl.textContent = 'Failed: ' + (await resp.text());
    return null;
  }
  statusEl.textContent = '';
  return resp.json();
}

async function animate(filename) {
  const prompt = window.prompt('Describe the motion (longer, detailed prompts work best):');
  if (!prompt) return;
  const slug = currentSlug;
  const result = await postJson(
    `/models/${slug}/animate`,
    { filename, prompt },
    'Animating... (several minutes; first run after idle is slower)',
  );
  if (result && slug === currentSlug) addGalleryImage(slug, result.filename);
}

async function setReference(filename) {
  if (!confirm('Replace the base image with this one?')) return;
  if (await postJson(`/models/${currentSlug}/reference`, { filename }, 'Updating reference...')) {
    referenceImg.src = `/data/models/${currentSlug}/reference.png?t=${Date.now()}`;
  }
}

function fileToBase64(file) {
  return new Promise((resolve, reject) => {
    const reader = new FileReader();
    reader.onload = () => resolve(reader.result.split(',')[1]); // strip "data:...;base64,"
    reader.onerror = reject;
    reader.readAsDataURL(file);
  });
}

document.getElementById('animate-reference-btn').addEventListener('click', () => animate('reference.png'));

newModelBtn.addEventListener('click', () => newModelDialog.showModal());
cancelNewModel.addEventListener('click', () => newModelDialog.close());

newModelForm.addEventListener('submit', async (e) => {
  e.preventDefault();
  const name = document.getElementById('new-model-name').value;
  const prompt = document.getElementById('new-model-prompt').value;
  const file = document.getElementById('new-model-file').files[0];
  if (!prompt && !file) {
    alert('Give a prompt or upload an image.');
    return;
  }
  newModelDialog.close();

  const body = { name, prompt };
  if (file) body.image_base64 = await fileToBase64(file);
  const model = await postJson(
    '/models',
    body,
    file ? 'Saving...' : 'Creating reference image... (cold start can take a minute or two)',
  );
  if (!model) return;
  newModelForm.reset();
  await loadModels();
  selectModel(model.slug);
});

generateForm.addEventListener('submit', async (e) => {
  e.preventDefault();
  if (!currentSlug) return;
  const prompt = promptInput.value;
  const isVideo = modeSelect.value === 'video';
  const slug = currentSlug;
  const result = await postJson(
    `/models/${slug}/${isVideo ? 'generate-video' : 'generate'}`,
    { prompt },
    isVideo
      ? 'Generating video... (scene still + animation, several minutes)'
      : 'Generating... (cold start can take a minute or two)',
  );
  if (!result) return;
  if (slug === currentSlug) addGalleryImage(slug, result.filename);
  promptInput.value = '';
});

loadModels();
