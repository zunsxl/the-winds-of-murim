#include "Hero/MurimHeroSurface.h"
#include "Components/PrimitiveComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Core/MurimCollisionChannels.h"
#include "Core/MurimConstants.h"
#include "Engine/StaticMesh.h"
#include "UObject/ObjectKey.h"

namespace
{
EMurimHeroSurface ClassifyMeshPath(const FString& Path)
{
	static const TPair<const TCHAR*, EMurimHeroSurface> Folders[] = {
	    {TEXT("/Meshes/Furniture/"), EMurimHeroSurface::Furniture},
	    {TEXT("/Meshes/Trade/"), EMurimHeroSurface::Furniture},
	    {TEXT("/Meshes/Street/"), EMurimHeroSurface::Furniture},
	    {TEXT("/Meshes/Plants/"), EMurimHeroSurface::Foliage},
	    {TEXT("/Meshes/Doors/"), EMurimHeroSurface::Door},
	    // Slim pieces among the harbour works. Galleries, the well, the hoist and its skids stay solid ground and
	    // walls.
	    {TEXT("/Meshes/Works/SM_AwningFrame_"), EMurimHeroSurface::Furniture},
	    {TEXT("/Meshes/Works/SM_Bollard"), EMurimHeroSurface::Furniture},
	    {TEXT("/Meshes/Works/SM_Capstan"), EMurimHeroSurface::Furniture},
	    {TEXT("/Meshes/Works/SM_LandingLamp"), EMurimHeroSurface::Furniture},
	    {TEXT("/Meshes/Works/SM_SlingRack"), EMurimHeroSurface::Furniture},
	    {TEXT("/Meshes/Works/SM_WeighingScale"), EMurimHeroSurface::Furniture},
	};
	for (const TPair<const TCHAR*, EMurimHeroSurface>& Folder : Folders)
	{
		if (Path.Contains(Folder.Key, ESearchCase::CaseSensitive))
		{
			return Folder.Value;
		}
	}
	return Path.Contains(TEXT("/Shuangjin/Meshes/"), ESearchCase::CaseSensitive) ? EMurimHeroSurface::Structure
	                                                                             : EMurimHeroSurface::Other;
}
} // namespace

EMurimHeroSurface FMurimHeroSurface::Classify(const UPrimitiveComponent* Component)
{
	check(IsInGameThread());
	if (!Component)
	{
		return EMurimHeroSurface::Other;
	}
	if (Component->GetCollisionObjectType() == ECC_MurimDoorLeaf)
	{
		return EMurimHeroSurface::Door;
	}
	if (Component->ComponentHasTag(MurimSceneTags::ResidentBody))
	{
		return EMurimHeroSurface::Furniture;
	}
	const UStaticMeshComponent* MeshComponent = Cast<UStaticMeshComponent>(Component);
	const UStaticMesh* Mesh = MeshComponent ? MeshComponent->GetStaticMesh() : nullptr;
	if (!Mesh)
	{
		return EMurimHeroSurface::Other;
	}
	static TMap<TObjectKey<UStaticMesh>, EMurimHeroSurface> Known;
	if (const EMurimHeroSurface* Found = Known.Find(Mesh))
	{
		return *Found;
	}
	return Known.Add(Mesh, ClassifyMeshPath(Mesh->GetPathName()));
}
