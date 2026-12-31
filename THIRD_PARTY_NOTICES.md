# 함께 쓰는 오픈소스

앱(dmg) 안에 들어 있는 외부 소프트웨어와 라이선스입니다. 각 라이선스 전문은 앱 안의
`Contents/Resources/engine/python/lib/python3.11/site-packages/<패키지>.dist-info` 에 들어 있습니다.

## 모델

- [Chatterbox](https://github.com/resemble-ai/chatterbox) (Resemble AI), MIT: 목소리 변환 모델 `s3gen.safetensors`, `conds.pt`

## 실행 환경

- [CPython 3.11](https://www.python.org) (PSF License), [python-build-standalone](https://github.com/astral-sh/python-build-standalone) 빌드
- 맥 창: [wry](https://github.com/tauri-apps/wry), [tao](https://github.com/tauri-apps/tao), [muda](https://github.com/tauri-apps/muda) (Apache-2.0 / MIT), [rfd](https://github.com/PolyMeilex/rfd) (MIT)

soxr(LGPL-2.1 이상)와 libsndfile(LGPL-2.1 이상, soundfile에 포함)은 별도 동적 라이브러리 파일로 들어 있어 교체할 수 있습니다.

## 파이썬 패키지

| 패키지 | 버전 | 라이선스 |
|---|---|---|
| aiofiles | 24.1.0 | Apache Software License |
| annotated-doc | 0.0.7 | MIT |
| annotated-types | 0.9.0 | MIT |
| anyio | 4.17.0 | MIT |
| audioread | 3.1.0 | MIT |
| brotli | 1.2.1 | MIT |
| catalogue | 2.0.10 | MIT License |
| certifi | 2026.11.20 | Mozilla Public License 2.0 (MPL 2.0) |
| cffi | 2.1.1 | MIT-0 |
| cfgv | 3.5.0 | MIT |
| charset-normalizer | 3.5.3 | MIT |
| chatterbox-tts | 0.1.7 | MIT License |
| click | 8.5.1 | BSD-3-Clause |
| cloudpickle | 3.1.3 | BSD-3-Clause |
| conformer | 0.3.2 | MIT License |
| decorator | 5.3.2 | BSD-2-Clause |
| Deprecated | 1.3.1 | MIT License |
| diffusers | 0.29.0 | Apache Software License |
| distlib | 0.4.5 | Python Software Foundation License |
| einops | 0.8.2 | MIT License |
| fastapi | 0.163.2 | MIT |
| ffmpy | 1.0.0 | MIT |
| filelock | 4.7.0 | MIT |
| fsspec | 2026.9.0 | BSD-3-Clause |
| groovy | 0.1.2 | MIT License |
| h11 | 0.16.0 | MIT License |
| hf-xet | 1.8.2 | Apache-2.0 |
| httpcore | 1.0.9 | BSD-3-Clause |
| httpx | 0.29.0 | BSD-3-Clause |
| huggingface_hub | 1.33.0 | Apache Software License |
| identify | 2.6.20 | MIT |
| idna | 3.22 | BSD-3-Clause |
| importlib_metadata | 10.2.0 | Apache-2.0 |
| jaconv | 0.5.0 | MIT License |
| Jinja2 | 3.1.6 | BSD License |
| joblib | 1.6.0 | BSD-3-Clause |
| lazy-importer | 0.1.0 | Apache-2.0 |
| lazy-loader | 0.6 | BSD-3-Clause |
| librosa | 0.11.0 | ISC License (ISCL) |
| llvmlite | 0.50.0 | BSD-2-Clause AND Apache-2.0 WITH LLVM-exception |
| markdown-it-py | 4.4.0 | MIT License |
| MarkupSafe | 3.0.4 | BSD-3-Clause |
| mdurl | 0.1.2 | MIT License |
| ml_dtypes | 0.5.4 | Apache-2.0 |
| mpmath | 1.3.0 | BSD License |
| msgpack | 1.2.4 | Apache-2.0 |
| narwhals | 2.31.0 | MIT |
| networkx | 3.6.1 | BSD-3-Clause |
| nodeenv | 1.12.0 | BSD License |
| numba | 0.68.1 | BSD License |
| numpy | 1.26.4 | BSD License |
| omegaconf | 2.4.0 | BSD License |
| onnx | 1.24.0 | Apache-2.0 |
| opentelemetry-api | 1.46.2 | Apache-2.0 |
| packaging | 26.4 | Apache-2.0 OR BSD-2-Clause |
| pandas | 3.0.6 | BSD License |
| pillow | 12.3.0 | MIT-CMU |
| platformdirs | 4.16.0 | MIT |
| pooch | 1.9.0 | BSD-3-Clause |
| pre_commit | 4.7.0 | MIT |
| protobuf | 7.37.1 | BSD-3-Clause |
| pycparser | 3.12 | BSD-3-Clause |
| pydantic | 2.14.4 | MIT |
| pydantic_core | 2.50.5 | MIT |
| pydub | 0.25.1 | MIT License |
| Pygments | 2.21.1 | BSD-2-Clause |
| pyloudnorm | 0.2.0 | MIT |
| python-dateutil | 4.0.0 | BSD-3-Clause |
| python-discovery | 1.9.16 | MIT |
| python-multipart | 0.0.37 | Apache-2.0 |
| pytz | 2026.6 | MIT License |
| PyYAML | 6.0.5 | MIT License |
| regex | 2026.12.32 | Apache-2.0 AND CNRI-Python |
| requests | 2.34.2 | Apache Software License |
| resemble-perth | 1.0.1 | MIT License |
| rich | 15.0.0 | MIT License |
| s3tokenizer | 0.3.0 | Apache2.0 |
| safehttpx | 0.1.9 | MIT License |
| safetensors | 0.5.3 | Apache Software License |
| scikit-learn | 1.9.1 | BSD-3-Clause |
| scipy | 1.17.1 | BSD License |
| semantic-version | 2.10.0 | BSD License |
| setuptools | 80.10.2 | MIT |
| shellingham | 1.5.4 | ISC License (ISCL) |
| soundfile | 0.14.0 | BSD License |
| soxr | 1.2.0 | LGPL-2.1-or-later |
| srsly | 2.5.6 | MIT License |
| starlette | 0.52.1 | BSD-3-Clause |
| sympy | 1.13.1 | BSD License |
| threadpoolctl | 3.8.0 | BSD-3-Clause |
| tokenizers | 0.22.2 | Apache Software License |
| tomlkit | 0.13.3 | MIT License |
| torch | 2.6.0 | BSD License |
| torchaudio | 2.6.0 | BSD License |
| tqdm | 4.70.2 | MPL-2.0 AND MIT |
| transformers | 5.2.0 | Apache 2.0 License |
| truststore | 0.10.5 | MIT |
| typer | 0.35.0 | MIT |
| typer-slim | 0.24.0 | MIT |
| typing-inspection | 0.4.5 | MIT |
| typing_extensions | 4.16.0 | PSF-2.0 |
| tzdata | 2026.6 | Apache-2.0 |
| urllib3 | 2.8.1 | MIT |
| uvicorn | 0.58.0 | BSD-3-Clause |
| wrapt | 2.5.2 | BSD-2-Clause |
| zipp | 4.1.2 | MIT |
