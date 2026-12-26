#pragma once

#include "CoreMinimal.h"
#include "Kismet/BlueprintFunctionLibrary.h"
#include "MurimCityAssemblyLibrary.generated.h"

class AActor;
class UMaterialInterface;
class UStaticMesh;
class UWorld;

/** How one run of repeated meshes renders and collides. */
USTRUCT(BlueprintType)
struct MURIMEDITOR_API FMurimBatchOptions
{
	GENERATED_BODY()

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Murim|Editor|City")
	FName CollisionProfile = TEXT("BlockAll");

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Murim|Editor|City")
	bool bCastShadow = true;

	/** Written to primitive data slot 3, which the weather material reads as fully sheltered. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Murim|Editor|City")
	bool bDry = false;

	/** Written to primitive data slot 1. The window paper of an unoccupied building stays dark at night. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Murim|Editor|City")
	bool bDarkWindows = false;

	/** Zero keeps the batch visible at every distance. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Murim|Editor|City")
	int32 CullDistanceCm = 0;

	/** Wind stops moving the mesh beyond this distance. Zero keeps the engine default. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Murim|Editor|City")
	int32 WindDistanceCm = 0;

	/** Small wares skip distance field lighting, so they never fill the global field. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Murim|Editor|City")
	bool bAffectIndirect = true;
};

/** Final build settings of one imported mesh. */
USTRUCT(BlueprintType)
struct MURIMEDITOR_API FMurimMeshSetup
{
	GENERATED_BODY()

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Murim|Editor|City")
	TObjectPtr<UStaticMesh> Mesh = nullptr;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Murim|Editor|City")
	bool bNanite = true;

	/** Thin cards: keep their area when simplified and close their distance field from both sides. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Murim|Editor|City")
	bool bFoliage = false;

	/** Trace against the fallback triangles instead of the authored hulls. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Murim|Editor|City")
	bool bComplexCollision = false;

	/** Share of triangles kept in the fallback mesh. Zero leaves it to the engine. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Murim|Editor|City")
	float FallbackShare = 0.0f;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Murim|Editor|City")
	float DistanceFieldScale = 1.0f;

	/** One material per slot, in slot order. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Murim|Editor|City")
	TArray<TObjectPtr<UMaterialInterface>> Materials;
};

/**
 * Editor-only bridge for the crossings map assembler. Python cannot register instanced components efficiently, so this
 * creates one actor per batch in a single call. Never linked into Test or Shipping runtime targets.
 */
UCLASS()
class MURIMEDITOR_API UMurimCityAssemblyLibrary : public UBlueprintFunctionLibrary
{
	GENERATED_BODY()

public:
	/** Applies every setting without an intermediate rebuild, then builds the whole batch in parallel. */
	UFUNCTION(BlueprintCallable, Category = "Murim|Editor|City")
	static void SetUpMeshes(const TArray<FMurimMeshSetup>& Setups);

	/** CustomData holds three floats per instance. Transforms are world space. */
	UFUNCTION(BlueprintCallable, Category = "Murim|Editor|City")
	static AActor* SpawnInstanceBatch(UWorld* World, const FString& Label, FName Folder, UStaticMesh* Mesh,
	                                  const TArray<FTransform>& Transforms, const TArray<float>& CustomData,
	                                  const FMurimBatchOptions& Options);
};
