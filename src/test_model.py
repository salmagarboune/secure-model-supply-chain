import torch
from model import FashionCNN

def main():
    model = FashionCNN()

    # Simuler un batch de 1 image de 28x28 pixels
    dummy_input = torch.randn(1, 1, 28, 28)

    # Passage dans le réseau
    output = model(dummy_input)

    print("Test du modèle CNN")
    print("------------------")
    print("Entrée :", dummy_input.shape)
    print("Sortie :", output.shape)
    print("Nombre de paramètres :", sum(p.numel() for p in model.parameters()))

    assert output.shape == (1, 10), "Erreur : dimensions de sortie incorrectes"

    print("\nTest réussi : le modèle retourne bien 10 scores.")

if __name__ == "__main__":
    main()
