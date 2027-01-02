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

	/** Optional fade-in start for distance culling. Zero defaults to 85% of CullDistanceCm. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Murim|Editor|City")
	int32 StartCullDistanceCm = 0;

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

	/** Skip Chaos physics cooking and runtime deserialization altogether (for NoCollision-only meshes). */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Murim|Editor|City")
	bool bDisableCollision = false;

	/** Trace simple authored hulls for both simple and complex queries, omitting the Chaos TriMesh BVH. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Murim|Editor|City")
	bool bSimpleCollisionOnly = false;

	/** Share of triangles kept in the fallback mesh. Zero leaves it to the engine. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Murim|Editor|City")
	float FallbackShare = 0.0f;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Murim|Editor|City")
	float DistanceFieldScale = 1.0f;

	/** Full 32-bit float UVs for large tiled architecture; half-precision suffices for small props and foliage. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Murim|Editor|City")
	bool bFullPrecisionUVs = true;

	/** One material per slot, in slot order. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Murim|Editor|City")
	TArray<TObjectPtr<UMaterialInterface>> Materials;
};

/** One instanced mesh batch packed into a shared container actor. */
USTRUCT(BlueprintType)
struct MURIMEDITOR_API FMurimBatchEntry
{
	GENERATED_BODY()

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Murim|Editor|City")
	FName ComponentName = NAME_None;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Murim|Editor|City")
	TObjectPtr<UStaticMesh> Mesh = nullptr;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Murim|Editor|City")
	TArray<FTransform> Transforms;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Murim|Editor|City")
	TArray<float> CustomData;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Murim|Editor|City")
	FMurimBatchOptions Options;
};

/**
 * Editor-only bridge for the crossings map assembler. Python cannot register instanced components efficiently, so this
 * creates packed instanced-mesh container actors and streaming sublevels in a single call. Never linked into Test or
 * Shipping runtime targets.
 */
UCLASS()
class MURIMEDITOR_API UMurimCityAssemblyLibrary : public UBlueprintFunctionLibrary
{
	GENERATED_BODY()

public:
	/** Applies every setting without an intermediate rebuild, then builds the modified batch in parallel. */
	UFUNCTION(BlueprintCallable, Category = "Murim|Editor|City")
	static void SetUpMeshes(const TArray<FMurimMeshSetup>& Setups, bool bSkipUnchangedBuild = false);

	/** CustomData holds three floats per instance. Transforms are world space. */
	UFUNCTION(BlueprintCallable, Category = "Murim|Editor|City")
	static AActor* SpawnInstanceBatch(UWorld* World, const FString& Label, FName Folder, UStaticMesh* Mesh,
	                                  const TArray<FTransform>& Transforms, const TArray<float>& CustomData,
	                                  const FMurimBatchOptions& Options);

	/** Packs multiple instanced mesh batches onto one container actor in the current level. */
	UFUNCTION(BlueprintCallable, Category = "Murim|Editor|City")
	static AActor* SpawnInstanceContainer(UWorld* World, const FString& Label, FName Folder,
	                                      const TArray<FMurimBatchEntry>& Entries);

	/** Creates a non-partitioned dynamic streaming sublevel (initially unloaded at runtime) and makes it current. */
	UFUNCTION(BlueprintCallable, Category = "Murim|Editor|City")
	static bool CreateStreamingSublevel(UWorld* World, const FString& PackagePath);

	/** Switches editor actor spawning back to the world's persistent level. */
	UFUNCTION(BlueprintCallable, Category = "Murim|Editor|City")
	static void SetCurrentLevelToPersistent(UWorld* World);

	/** Saves every loaded streaming sublevel attached to World. */
	UFUNCTION(BlueprintCallable, Category = "Murim|Editor|City")
	static bool SaveStreamingSublevels(UWorld* World);

	/** Loads all streaming sublevels in the editor world for read-only inspection or shelter baking. */
	UFUNCTION(BlueprintCallable, Category = "Murim|Editor|City")
	static void EnsureStreamingSublevelsLoaded(UWorld* World);

	/** Flood the surveyed streets and buildings with a resident-sized body. Writes only to Saved/Crossings. */
	UFUNCTION(BlueprintCallable, Category = "Murim|Editor|City")
	static bool SurveyFootpaths(UWorld* World, int32 PitchCm, const TArray<FVector>& Seeds);

	/** Returns the indices of straight runs that fail a live sweep in either direction. */
	UFUNCTION(BlueprintCallable, Category = "Murim|Editor|City")
	static TArray<int32> CheckFootpathRuns(UWorld* World, const TArray<FVector>& Points, const TArray<FIntPoint>& Runs);
};
