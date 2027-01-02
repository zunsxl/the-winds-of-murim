#include "Residents/MurimFootpathData.h"
#include "Core/MurimConfigFileLoader.h"
#include "Core/MurimConstants.h"
#include "Dom/JsonObject.h"
#include "Dom/JsonValue.h"
#include "Misc/Paths.h"

namespace MurimFootpathJson
{
using FValue = TSharedPtr<FJsonValue>;
using FRows = TArray<FValue>;
constexpr int32 MaxPages = 192;

bool Number(const FValue& Value, double& Out)
{
	return Value && Value->Type == EJson::Number && Value->TryGetNumber(Out) && FMath::IsFinite(Out);
}

bool Index(const FValue& Value, int32 Maximum, int32& Out)
{
	double N = 0.0;
	if (!Number(Value, N) || N < 0.0 || N > Maximum || N != FMath::RoundToDouble(N))
	{
		return false;
	}
	Out = static_cast<int32>(N);
	return true;
}

bool Matches(const FJsonObject& Object, const TCHAR* Key, int32 Expected)
{
	int32 Actual;
	return Index(Object.TryGetField(Key), Expected, Actual) && Actual == Expected;
}

bool Id(const FValue& Value, FString& Out)
{
	return Value && Value->Type == EJson::String && Value->TryGetString(Out) && !Out.IsEmpty() && Out.Len() <= 80;
}

/** Pages may refer to points on later pages. Only publish after validating the combined network. */
struct FPages
{
	int32 PointCount = 0;
	int32 LinkCount = 0;
	int32 PlaceCount = 0;
	int32 ObstacleCount = 0;
	TArray<FVector> Points;
	TArray<FVector> CartWay;
	TArray<FMurimFootpathObstacle> Obstacles;
	TArray<FMurimFootpathLink> Links;
	TMap<FString, int32> Places;

	bool ReadIndex(const FJsonObject& Root, const FRows*& Hashes)
	{
		if (!ReadRows(Root, TEXT("cartWay"), 128, &FPages::AddPoint) || Points.Num() < 2)
		{
			return false;
		}
		CartWay = MoveTemp(Points);
		return Matches(Root, TEXT("schemaVersion"), 1) &&
		       Index(Root.TryGetField(TEXT("pointCount")), FMurimFootpaths::MaxPoints, PointCount) && PointCount >= 2 &&
		       Index(Root.TryGetField(TEXT("linkCount")), FMurimFootpaths::MaxLinks, LinkCount) &&
		       LinkCount >= PointCount - 1 &&
		       Index(Root.TryGetField(TEXT("placeCount")), FMurimFootpaths::MaxPlaces, PlaceCount) && PlaceCount > 0 &&
		       Index(Root.TryGetField(TEXT("obstacleCount")), FMurimFootpaths::MaxObstacles, ObstacleCount) &&
		       Root.TryGetArrayField(TEXT("pages"), Hashes) && !Hashes->IsEmpty() && Hashes->Num() <= MaxPages;
	}

	bool AddPoint(const FRows& Row)
	{
		FVector P;
		if (Row.Num() != 3 || !Number(Row[0], P.X) || !Number(Row[1], P.Y) || !Number(Row[2], P.Z))
		{
			return false;
		}
		Points.Add(P);
		return true;
	}

	bool AddObstacle(const FRows& Row)
	{
		FMurimFootpathObstacle Box;
		if (Row.Num() != 7 || !Number(Row[0], Box.Centre.X) || !Number(Row[1], Box.Centre.Y) ||
		    !Number(Row[2], Box.Centre.Z) || !Number(Row[3], Box.Extent.X) || !Number(Row[4], Box.Extent.Y) ||
		    !Number(Row[5], Box.Extent.Z) || !Number(Row[6], Box.YawDeg))
		{
			return false;
		}
		Obstacles.Add(Box);
		return true;
	}

	bool AddLink(const FRows& Row)
	{
		FMurimFootpathLink Link;
		if ((Row.Num() != 2 && Row.Num() != 3) || !Index(Row[0], PointCount - 1, Link.A) ||
		    !Index(Row[1], PointCount - 1, Link.B))
		{
			return false;
		}
		if (Row.Num() == 3)
		{
			if (!Id(Row[2], Link.DoorId))
			{
				return false;
			}
			if (Link.DoorId.Equals(TEXT("cart"), ESearchCase::CaseSensitive))
			{
				Link.bCartCrossing = true;
				Link.DoorId.Reset();
			}
		}
		Links.Add(MoveTemp(Link));
		return true;
	}

	bool AddPlace(const FRows& Row)
	{
		FString Name;
		int32 Point;
		if (Row.Num() != 2 || !Id(Row[0], Name) || !Index(Row[1], PointCount - 1, Point) || Places.Contains(Name))
		{
			return false;
		}
		Places.Add(MoveTemp(Name), Point);
		return true;
	}

	bool ReadRows(const FJsonObject& Page, const TCHAR* Key, int32 Remaining, bool (FPages::*Add)(const FRows&))
	{
		const FRows* Rows = nullptr;
		if (!Page.TryGetArrayField(Key, Rows) || Rows->Num() > Remaining)
		{
			return false;
		}
		for (const FValue& Value : *Rows)
		{
			const FRows* Row = nullptr;
			if (!Value || !Value->TryGetArray(Row) || !(this->*Add)(*Row))
			{
				return false;
			}
		}
		return true;
	}

	bool ReadPage(const FJsonObject& Page, int32 PageNumber)
	{
		return Matches(Page, TEXT("schemaVersion"), 1) && Matches(Page, TEXT("page"), PageNumber) &&
		       ReadRows(Page, TEXT("points"), PointCount - Points.Num(), &FPages::AddPoint) &&
		       ReadRows(Page, TEXT("links"), LinkCount - Links.Num(), &FPages::AddLink) &&
		       ReadRows(Page, TEXT("places"), PlaceCount - Places.Num(), &FPages::AddPlace) &&
		       ReadRows(Page, TEXT("obstacles"), ObstacleCount - Obstacles.Num(), &FPages::AddObstacle);
	}

	bool Complete() const
	{
		return Points.Num() == PointCount && Links.Num() == LinkCount && Places.Num() == PlaceCount &&
		       Obstacles.Num() == ObstacleCount;
	}
};
} // namespace MurimFootpathJson

bool FMurimFootpathData::Load(FMurimFootpaths& Out, const FString& OverrideFolder)
{
	using namespace MurimFootpathJson;
	Out = FMurimFootpaths{};
	const FString Folder =
	    OverrideFolder.IsEmpty() ? UMurimConfigFileLoader::ResolveDataFilePath(TEXT("Footpaths")) : OverrideFolder;
	FString File = TEXT("Index.json");
	FString Fault = TEXT("invalid index");
	const auto Fail = [&]()
	{
		UE_LOG(LogMurimGame, Warning, TEXT("Config 'Footpaths' failed validation in %s (%s)."), *File, *Fault);
		return false;
	};
	FPages Data;
	TSharedPtr<FJsonObject> Root;
	const FRows* Hashes = nullptr;
	if (!UMurimConfigFileLoader::LoadBoundedJsonFromDisk(FPaths::Combine(Folder, File), File, Root, Fault) ||
	    !Data.ReadIndex(*Root, Hashes))
	{
		return Fail();
	}
	for (int32 I = 0; I < Hashes->Num(); ++I)
	{
		File = FString::Printf(TEXT("%03d.json"), I);
		Fault = TEXT("invalid page");
		FString Hash;
		TSharedPtr<FJsonObject> Page;
		if (!Id((*Hashes)[I], Hash) || Hash.Len() != 64 ||
		    !UMurimConfigFileLoader::LoadBoundedJsonFromDisk(FPaths::Combine(Folder, File), File, Page, Fault, &Hash) ||
		    !Data.ReadPage(*Page, I))
		{
			return Fail();
		}
	}
	File = TEXT("Index.json");
	Fault = TEXT("inconsistent counts or invalid network");
	if (!Data.Complete() || !Out.Build(MoveTemp(Data.Points), MoveTemp(Data.Links), MoveTemp(Data.Places),
	                                   MoveTemp(Data.CartWay), MoveTemp(Data.Obstacles)))
	{
		return Fail();
	}
	return true;
}
