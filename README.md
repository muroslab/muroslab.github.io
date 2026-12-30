# Muros Lab. 홈페이지

Multi-robot System Lab (한국공학대학교) 홈페이지의 원본입니다.
`content/` 폴더의 글 파일을 고쳐서 올리면 GitHub 가 사이트를 자동으로 다시 만들어 배포합니다.

## 1. GitHub 에 처음 올리기 (한 번만)

1. GitHub 에서 새 저장소를 만듭니다. (공개 저장소여야 무료로 Pages 를 쓸 수 있습니다.)
   - 주소를 `https://<계정>.github.io/` 로 쓰려면 저장소 이름을 `<계정>.github.io` 로,
   - `https://<계정>.github.io/<저장소>/` 로 쓰려면 원하는 이름으로 만듭니다.
2. 이 폴더의 파일을 모두 저장소의 `main` 브랜치에 올립니다. (`.github` 폴더 포함)
3. 저장소 **Settings → Pages → Build and deployment → Source** 를 **GitHub Actions** 로 바꿉니다.
4. **Actions** 탭에서 "Deploy website" 가 초록색으로 끝나면 위 주소에서 사이트가 열립니다.
5. 주소가 정해지면 `site.yml` 의 `url:` 에 적어 주세요. (검색엔진·공유 미리보기용, 선택 사항)

학교 도메인(예: `lab.tukorea.ac.kr`)을 연결하려면 Settings → Pages → Custom domain 에 주소를 넣고,
학교 전산 담당 부서에 해당 주소의 CNAME 을 `<계정>.github.io` 로 등록해 달라고 요청하면 됩니다.

## 2. 내용 고치기

GitHub 웹 화면에서 파일을 열고 연필 아이콘으로 수정한 뒤 "Commit changes" 를 누르면 1~2분 뒤 반영됩니다.

| 고칠 내용 | 파일 | 방법 |
|---|---|---|
| 소식 (News) | `content/news.md` | 해당 구역 맨 위에 한 줄 추가: `- [2027.01.15] (Publication) 내용 [Publications](publications.html)` |
| 논문·특허·수상 | `content/publications.md` | 해당 구역 맨 위에 한 줄 추가: `- (22) 저자, "제목," 학술지, ... **(SCIE)**` |
| 구성원 | `content/people.yml` | 사진을 `assets/img/people/` 에 넣고 이름·사진 파일명·연구 분야 입력 |
| 연구 분야 | `content/research.yml` | 설명 문단, 유튜브 영상 ID, 그림 |
| 과제 | `content/projects.md` | 진행 과제는 `### 과제명` + 항목, 종료 과제는 한 줄 |
| 강의 | `content/courses.md` | `### 학기` 아래에 `- 과목 / 시간 / 강의실` |
| 갤러리 | `content/gallery.yml` | 사진을 `assets/img/gallery/` 에 넣고 파일명·설명 입력 |
| 모집 안내 | `content/recruit.md` | 한국어·영어 구역을 각각 수정 |
| 연락처, 메뉴, 첫 화면 슬라이드·하이라이트·공지 | `site.yml` | |
| 색, 글꼴 | `assets/css/style.css` 맨 위 `:root` | |

각 파일 맨 위에 작성법이 적혀 있습니다.
소식 분류는 `Publication, People, Project, Award, Patent, Event` 중 하나를 씁니다.
`.yml` 파일에서는 글자에 콜론(:)이나 따옴표가 들어가면 전체를 "큰따옴표"로 감싸 주세요.

형식이 틀리면 Actions 탭의 "Deploy website" 가 빨간색으로 실패하고, 어느 파일 몇 번째 줄인지 알려 줍니다.
이때 기존 사이트는 그대로 유지됩니다.

### 사진과 영상

- 사진은 긴 쪽 1600px 이하 JPG 로 줄여서 올리면 충분합니다. 구성원 사진은 세로형(4:5)이 잘 맞습니다.
- 갤러리 목록은 모든 사진이 같은 높이로 나옵니다(세로형 한 칸, 가로형 두 칸). `content/gallery.yml` 의 `crop` 으로 목록에 보일 부분을 정하면 인물 크기를 비슷하게 맞출 수 있고, 사진을 누르면 원본 전체가 보입니다. 목록용 사진은 빌드할 때 자동으로 만들어집니다.
- Projects 의 지원 기관 로고는 빌드할 때 둘레 여백을 잘라 내고 비슷한 크기로 맞춥니다. 새 로고는 `assets/img/funding/` 에 넣기만 하면 됩니다.
- 유튜브 영상은 주소 `watch?v=` 뒤의 ID 를 적습니다. 미리보기 그림(thumb)은 `assets/img/videos/` 에 `<ID>.jpg` 로 넣습니다.
- 로고(`assets/img/logo/`)는 원본 AI 파일에서 뽑은 벡터(SVG)입니다.
- GitHub Pages 는 페이지를 방문자 브라우저에 최대 10분 동안 저장해 둡니다. 수정 직후 옛 페이지가 보이는 일을 줄이기 위해, 각 페이지는 열릴 때 `version.txt` 를 확인하고 새 판이 올라와 있으면 스스로 한 번 다시 읽습니다.
- 갤러리 사진 중 원본을 찾지 못한 것은 기존 Google Sites 화면에서 옮겨 온 것이라 해상도가 낮습니다.
  원본 파일이 있으면 같은 이름으로 덮어쓰면 됩니다.

## 3. 내 컴퓨터에서 미리보기 (선택)

```bash
pip install -r requirements.txt
python build.py --serve     # http://localhost:8000
```

## 폴더 구조

```
site.yml            사이트 전체 설정 (이름, 메뉴, 연락처, 첫 화면)
content/            페이지별 내용
templates/          페이지 틀 (HTML)
assets/css, js      디자인과 동작
assets/img          로고, 구성원·갤러리·연구 사진, 영상 미리보기
build.py            content + templates → _site/ 로 사이트를 만드는 스크립트
.github/workflows   자동 배포 설정
```
