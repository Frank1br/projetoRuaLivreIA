"""
RuaLivreIA - Análise paraconsistente de imagens
================================================

Roda o pipeline completo do sistema especialista (YOLO -> mu, OpenCV -> lambda,
NAP/ParaExtrctr) em uma imagem ou pasta e imprime o resultado no formato da
Tabela 1 do artigo.

Uso:
    python scripts/analisar_imagens.py tests/fixtures/
    python scripts/analisar_imagens.py foto.jpg --sem-gauss
    python scripts/analisar_imagens.py pasta/ --kernel 9
"""
import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.services.detection_service import analisar_imagem, ImagemIlegivelError  # noqa: E402

EXTENSOES = {".jpg", ".jpeg", ".png", ".webp", ".bmp"}


def listar_imagens(caminho: Path) -> list[Path]:
    if caminho.is_dir():
        return sorted(p for p in caminho.iterdir() if p.suffix.lower() in EXTENSOES)
    return [caminho]


def main():
    parser = argparse.ArgumentParser(description="Análise LPA2v de imagens")
    parser.add_argument("caminho", type=Path, help="Imagem ou pasta de imagens")
    grupo = parser.add_mutually_exclusive_group()
    grupo.add_argument("--kernel", type=int, default=None,
                       help="Kernel do filtro Gaussiano (padrão: GAUSS_KERNEL do .env)")
    grupo.add_argument("--sem-gauss", action="store_true", help="Canny sem filtro Gaussiano")
    args = parser.parse_args()

    kernel = 0 if args.sem_gauss else args.kernel
    imagens = listar_imagens(args.caminho)
    if not imagens:
        sys.exit(f"Nenhuma imagem encontrada em {args.caminho}")

    cab = f"{'Imagem':<32} {'μ':>7} {'λ':>7} {'Gc':>8} {'Gct':>8} {'d':>7} {'GcR':>8} {'μER':>7}  Estado"
    print(cab)
    print("-" * len(cab))
    for img in imagens:
        try:
            lpa = analisar_imagem(str(img), kernel_gauss=kernel)["analise_paraconsistente"]
        except ImagemIlegivelError:
            print(f"{img.name[:32]:<32} imagem ilegivel (formato nao suportado pelo OpenCV)")
            continue
        print(f"{img.name[:32]:<32} {lpa['mu']:>7.4f} {lpa['lambda']:>7.4f} "
              f"{lpa['grau_certeza']:>8.4f} {lpa['grau_contradicao']:>8.4f} "
              f"{lpa['distancia_logica']:>7.4f} {lpa['grau_certeza_real']:>8.4f} "
              f"{lpa['evidencia_real_resultante']:>7.4f}  {lpa['estado_logico']}")


if __name__ == "__main__":
    main()
